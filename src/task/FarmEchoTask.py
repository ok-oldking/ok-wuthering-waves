import re
import cv2
import time

import numpy as np

from ok import Logger, TaskDisabledException, FinishedException, WaitFailedException, color_range_to_bound
from src.task.BaseCombatTask import BaseCombatTask, CharDeadException, CharRevivedException, white_color
from src.task import boss_picker
from src.task.BaseWWTask import FIELD_BOSS_COUNT, RECHALLENGE_TEXT, TEAM_SCREEN_FEATURES, invert_for_ocr
from src.task.WWOneTimeTask import WWOneTimeTask
from ok import find_boxes_by_name
from src.task.task_icons import task_icon

logger = Logger.get_logger(__name__)
DIRECT_REALM = object()
DIRECT_WORLD = object()


class RealmRestartError(WaitFailedException):
    """An unverified restart must bypass generic dialog and teleport recovery.

    它继承 ``WaitFailedException``（那类异常默认允许重开浏览器恢复），但它表示
    "重新挑战到底有没有进去没确认"：角色可能已经在本里、也可能刚复活。重开浏览器会
    把这个上下文一起丢掉，下一轮从传送重新开始，等于把"未确认"当成"没进本"重来，
    更容易刷到一半就断。所以显式标记为不可重启，交给上层停止等人工看一眼。
    """

    no_cloud_restart = True


def _cloud_auto_restart_enabled(task) -> bool:
    """云鸣潮 + 传送进本 + 用户把「Cloud Error Restarts」调大于 0 时才自动重启浏览器续刷。

    传送关掉（自己走进副本）时，重启浏览器会退回大世界还得手动跑图进本，不如沿用
    原来的「领奖/月卡/断线」轻量重试；本地客户端也不做重启；次数默认 0（关闭），
    因为重开浏览器要重新排队进云游戏。任务子类或测试替身没有这些能力时按不启用处理。
    """
    try:
        # DailyTask can call this task inline. Never restart its browser.
        if getattr(getattr(task, 'executor', None), 'current_task', task) is not task:
            return False
        teleport = getattr(task, 'teleport_to_boss_enabled', None)
        is_browser = getattr(task, 'is_browser', None)
        if not (teleport and teleport() and is_browser and is_browser()):
            return False
        from src.cloud_restart import restart_limit
        return restart_limit(task) > 0
    except Exception as error:  # 设备尚未就绪时取不到，按不启用处理
        logger.debug(f'farm 4c cloud restart check failed: {error}')
        return False


class FarmEchoTask(WWOneTimeTask, BaseCombatTask):
    owns_switch_healer_config = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.description = "Click Start after Entering Dungeon or Teleporting to The Boss"
        self.name = "🌀 Farm 4C Echo in Dungeon/World"
        self.icon = task_icon('boss')
        self.group_name = 'Daily Activities'
        self.group_icon = task_icon('category-daily')
        self.default_config.update({
            'Teleport to Boss': 'No',
            'Boss Level': "80",
            'Boss': 'Other',
            'Repeat Farm Count': 10000,
            'Combat Wait Time': 0,
            'Echo Pickup Method': 'Walk',
            'Use Liberation': True,
            'Switch to Healer before and after Combat': True,
            'Which Weekly Boss to Teleport': 1,
            'Which Boss Challenge to Teleport': 1,
            **dict.fromkeys(boss_picker.IDS.values(), 0),  # 0 keeps selection by number.
            'Which Special Nightmare to Teleport': 1,
            'Cloud Error Restarts': '0',
        })
        self.config_description.update({
            'Boss': 'Select boss profile (includes Combat Wait Time)',
            'Teleport to Boss': 'Teleport to Boss in F2 Menu',
            'Boss Level': "Choose the Lowest that Drop a Echo",
            'Combat Wait Time': 'Wait time before each combat (seconds), overrides Boss profile if set',
            'Use Liberation': 'Do not use Liberation to Save Time',
            'Switch to Healer before and after Combat': 'Better Chance to Keep Character Alive',
            'Which Weekly Boss to Teleport': 'From Top to Bottom, Starting with 1',
            'Which Boss Challenge to Teleport': 'From Top to Bottom, Starting with 1',
            'Which Special Nightmare to Teleport': 'From Top to Bottom, Starting with 1',
            'Cloud Error Restarts': 'Cloud game only: how many times the browser may restart after a freeze, '
                                    'a disconnect or a screen that keeps timing out, before the task stops. '
                                    '0 keeps the old behaviour (no restart). Entering the cloud game again can '
                                    'queue or use play time, so this is off by default.',
        })
        self.find_echo_method = ['Yolo', 'Run in Circle', 'Walk']
        self.config_type['Teleport to Boss'] = {'type': "drop_down",
                                                'options': ['No', 'Weekly Challenge',
                                                            'Boss Challenge', 'Special Nightmare'],
                                                'sub_configs': {
                                                    'Weekly Challenge': ['Which Weekly Boss to Teleport', 'Boss Level'],
                                                    'Boss Challenge': ['Which Boss Challenge to Teleport',
                                                                       'Boss Level'],
                                                    'Special Nightmare': ['Which Special Nightmare to Teleport',
                                                                          'Boss Level'],
                                                }}
        self.config_type['Boss Level'] = {'type': "drop_down", 'options': ['50', '60', '70', '80', '90'], }
        self.config_type['Echo Pickup Method'] = {'type': "drop_down", 'options': self.find_echo_method}
        self.config_type['Cloud Error Restarts'] = {'type': "drop_down", 'options': ['0', '1', '3', '5']}
        self.boss_list = ['Other', 'Hyvatia', 'Fallacy of No Return', 'Sentry Construct', 'Lorelei', 'Lioness of Glory',
                          'Nightmare: Hecate', 'Fenrico', 'Nameless Explorer']
        self.config_type['Boss'] = {'type': "drop_down", 'options': self.boss_list}
        self.combat_end_condition = self.find_echos
        self.total_weekly_number = len(boss_picker.NAMES[boss_picker.WEEKLY])
        self.total_boss_number = FIELD_BOSS_COUNT
        # F2 Nightmare Purification list: nightmare nests, then special nightmares
        self.nightmare_structure = [5, 10]
        self.add_exit_after_config()
        self._has_treasure = False
        self._in_realm = False
        self._farm_start_time = time.time()
        self.last_night_change = 0
        self.aim_boss = None
        self.combat_wait_time = 0
        self.set_night = False
        self.bypass_end_wait = False
        self._teleport_walk_result = None
        self._just_entered_boss_realm = False
        self.boss_dict = {
            '伪作的神王': {'name': r'伪作的神王'},
            '异构武装': {'name': r'(异构武装|加尔古耶)', 'set_combat_wait': 5},
            '荣耀狮像': {'name': r'(狮像|亚狮诺索)', 'set_combat_wait': 5},
            '罗蕾莱': {'name': r'(罗蕾莱|夜之女皇)', 'set_night': True},
        }
        self.is_revived = False

    def on_combat_check(self):
        if not self._in_realm:
            self.incr_drop(self.pick_f(handle_claim=True))
        self.in_realm_check(20)
        return True

    def _unbuffed_non_main_target(self, current_char, candidates):
        # 刷声骸以主C输出为主：奶没带变奏时不去切另一个没增益的奶，直接回主C
        if current_char.is_healer:
            candidates = [char for char in candidates if not char.is_healer]
        return super()._unbuffed_non_main_target(current_char, candidates)

    def revive_action(self):
        if self._in_realm:
            # 副本内只有开启传送才能回到 boss，此时先退本回血，由 do_run 重新传送
            if not self.teleport_to_boss_enabled():
                return False
            return super().revive_action()
        try:
            self.close_revive_popup()
            self.teleport_to_heal()
            self.run_until(lambda: False, 's', 1, running=True)
            self.teleport_to_nearest_boss()
            self.sleep(0.5)
            self.run_until(lambda: self.in_combat() or self.find_treasure_icon(), 'w', time_out=12, running=True,
                           target=True)
            self.execute_treasure_hunt()
        except TaskDisabledException:
            raise
        except Exception as error:
            logger.error('Open-world boss recovery failed', error)
            return False
        self.is_revived = True
        return True

    def run(self, retries=3):
        """刷 4C 入口。

        云鸣潮且开了传送时，异常交给 src.cloud_restart：重启浏览器、重新进入大世界，
        再按配置传送回首领继续刷，而不是一次识别超时就停掉任务。
        """
        if _cloud_auto_restart_enabled(self):
            from src.cloud_restart import run_with_cloud_restart
            self.log_info('cloud game: on error the browser will restart and teleport back to the boss')
            return run_with_cloud_restart(self, lambda: self.farm_once(retries),
                                          name=getattr(self, 'name', None))
        return self.farm_once(retries)

    def farm_once(self, retries=3):
        # 一条龙经 run_task_by_class 调用时执行器不会设置 start_time, 每小时声骸数会按 1970 年起算而恒为 0;
        # 领奖/月卡重试会再次进入 run, 已有计数时不重新计时
        if not self.info.get('Echo Count'):
            self.start_time = time.time()
        WWOneTimeTask.run(self)
        self.use_liberation = self.config.get('Use Liberation')
        try:
            return self.do_run()
        except TaskDisabledException as e:
            pass
        except RealmRestartError:
            raise
        except Exception as e:
            logger.error('farm 4c error, try handle monthly card', e)
            # 有上限: 认不出的双按钮弹窗会被当成领奖弹窗关掉, 重进后又弹, 无限循环 (#1649)
            # 重跑 farm_once 而不是 run: 云游戏自动重启由外层恢复链统一计次，否则
            # 两层各自计数、重启次数会相乘。
            if retries > 0 and (self.handle_claim_button() or self.handle_monthly_card()
                                or self.handle_cloud_disconnect()):
                return self.farm_once(retries - 1)
            raise

    def post_init(self):
        super().post_init()
        try:
            locale = self.executor.locale
            language = locale.name() if hasattr(locale, 'name') else str(locale)
            if language == 'zh_CN' or self.game_lang == 'zh_CN' or any(
                    self.config.get(key) for key in boss_picker.IDS.values()):
                boss_picker.install_ui(self)
        except (ImportError, AttributeError) as exc:
            logger.info(f'Boss portrait editor unavailable: {exc}')

    def _boss_profile(self):
        if self._portrait_target:
            mode, _, name, _ = self._portrait_target
            return boss_picker.PROFILES.get(name, 'Other') if mode == boss_picker.FIELD else 'Other'
        return self.config.get('Boss')

    def _teleport_mode(self):
        if self._portrait_target:
            return self._portrait_target[0]
        return self.config.get('Teleport to Boss', 'No')

    _portrait_target = None

    def do_run(self, max_recovery_retries=3):
        target = boss_picker.selected(self.config)
        if target and self.game_lang != 'zh_CN':
            raise RuntimeError('F2 portrait matching requires a Simplified Chinese game client')
        self._portrait_target = target
        try:
            self.aim_boss = None
            return self._farm_rounds(max_recovery_retries)
        finally:
            self._portrait_target = None

    def _farm_rounds(self, max_recovery_retries):
        count = 0
        recovery_retries = 0
        self.realm_entry_at_heal_point = False
        self._in_realm = self.in_realm()
        self.manage_boss_parameters()
        self.log_info(self.tr('in_realm: {_in_realm}').format(_in_realm=self._in_realm))
        self._farm_start_time = time.time()
        self._has_treasure = False
        self.is_revived = False
        self.init_parameters()
        if self.teleport_to_boss_enabled():
            self.teleport_to_configured_boss_and_prepare()
        while count < self.config.get("Repeat Farm Count", 0):
            round_start_count = count
            try:
                self.in_realm_check(60)
                self.log_debug(f'start farming {count} {self._in_realm}')
                if not self.is_revived:
                    self.manage_boss_interactions()
                else:
                    self.is_revived = False
                if self._just_entered_boss_realm:
                    self._just_entered_boss_realm = False
                elif not self.in_combat():
                    if self._in_realm and not self.in_world():
                        self.restart_in_realm()
                    else:
                        if self._has_treasure:
                            self.wait_until(
                                lambda: self.find_treasure_icon() or self.in_combat(
                                    target=True) or self.find_f_with_text(),
                                time_out=5, raise_if_not_found=False)
                        if not self.in_combat():
                            self.log_info(self.tr('not in combat try click restart'))
                            if self.walk_to_treasure_and_restart():
                                self.handle_boss_restart_after_treasure()
                            else:
                                self.scroll_and_click_buttons()

                count += 1
                self.log_info(self.tr('start wait in combat'))
                if not self._in_realm and not self._has_treasure and not self.in_combat():
                    self.go_to_boss_minimap()
                    self.execute_treasure_hunt()

                self.sleep(self.combat_wait_time)
                self.log_info(self.tr('combat_wait_time: {combat_wait_time}').format(combat_wait_time=self.combat_wait_time))
                self.check_boss_name()

                self.combat_once(wait_combat_time=5, raise_if_not_found=False)

                if self.pick_echo():
                    logger.info(f'farm echo on the face')
                    dropped = True
                else:
                    self.middle_click(after_sleep=0.2)
                    if self.config.get('Echo Pickup Method', "Yolo") == "Yolo":
                        dropped = \
                            self.yolo_find_echo(turn=self._in_realm, use_color=False, time_out=self.yolo_time_out,
                                                threshold=self.yolo_threshold)[0]
                        logger.info(f'farm echo yolo find {dropped}')
                    elif self.config.get('Echo Pickup Method', "Yolo") == "Run in Circle":
                        dropped = self.run_in_circle_to_find_echo(circle_count=2)
                        logger.info(f'farm echo walk_circle_find_echo {dropped}')
                    else:
                        dropped = self._walk_for_farm_echo()
                        logger.info(f'farm echo walk_find_echo {dropped}')
                self.incr_drop(dropped)
                if not self.bypass_end_wait:
                    if dropped and not self._has_treasure:
                        self.wait_until(self.in_combat, raise_if_not_found=False, time_out=5)
                    else:
                        self.wait_until(self.in_combat, raise_if_not_found=False, time_out=1)
            except CharRevivedException:
                if not self.is_revived and not self.teleport_to_boss_enabled():
                    raise
                recovery_retries += 1
                if recovery_retries >= max_recovery_retries:
                    self.log_info(self.tr('farm 4c: exceeded recovery retries ({max_recovery_retries}), stop farming').format(max_recovery_retries=max_recovery_retries),
                                  notify=True)
                    return
                count = round_start_count  # 死亡那一轮不计入刷取次数
                if self.is_revived:
                    continue
                self.log_info(self.tr('farm 4c: death recovered, teleport to boss again'))
                self.realm_entry_at_heal_point = True  # 恢复后站在信标上; 走大世界进本时会被重置
                self.teleport_to_configured_boss_and_prepare()
                continue
            except (TaskDisabledException, CharDeadException, RealmRestartError):
                raise
            except Exception as e:
                if self.should_reteleport_after_farm_exception():
                    self.log_error(self.tr('Farm failed after walking into boss combat, teleporting again'), e)
                    self.is_revived = False
                    self.teleport_to_configured_boss_and_prepare()
                    continue
                raise

    def _walk_for_farm_echo(self):
        if not self._in_realm or self._boss_profile() != 'Fenrico':
            return self.walk_find_echo()
        target = self.absorb_echo_text()
        if target is None:
            return self.walk_find_echo()

        deadline = time.monotonic() + 10

        def check():
            if time.monotonic() >= deadline:
                return 'timeout'
            if self.in_combat():
                return 'combat'
            if self.find_f_with_text(target_text=target):
                return 'absorb'

        def wait(seconds):
            # A zero timeout means the framework default, not an immediate return.
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return 'timeout'
            return self.wait_until(check, time_out=min(seconds, remaining), settle_time=0)

        # do_run has already checked for a nearby echo and centered the camera.
        for key, seconds in (('w', 7), ('s', 2)):
            state = check()
            if not state and time.monotonic() < deadline:
                logger.info(f'Fenrico: searching for Absorb, {key} for up to {seconds}s')
                self.send_key_down(key)
                try:
                    state = wait(seconds)
                finally:
                    try:
                        self.send_key_up(key)
                    except TaskDisabledException:
                        # The normal key-up path checks cancellation before sending.
                        self.executor.interaction.send_key_up(key)
                        raise
            # Recheck after releasing the key, including at the end of each leg.
            if state not in ('combat', 'timeout'):
                state = wait(.5)
            if state == 'combat':
                logger.info('Fenrico: back in combat, stop searching')
                return False
            if state == 'timeout' or time.monotonic() >= deadline:
                break
            if state == 'absorb':
                self.send_key('f')
                if not self.handle_claim_button():
                    return True
        logger.info('Fenrico: no Echo collected within the search window')
        return False

    def realm_restart_state(self, *, allow_realm=True):
        if self.ocr(0.25, 0.48, 0.75, 0.63, match=re.compile(
                r'重新[连連]接|reconnecting|network error', re.IGNORECASE)):
            return None
        if self.find_one('claim_cancel_button_hcenter_vcenter'):
            # The same button edge also appears in unrelated two-button dialogs.
            buttons = self.ocr(0.22, 0.56, 0.45, 0.70, match=RECHALLENGE_TEXT)
            return buttons[0] if len(buttons) == 1 else None
        if self.in_world():
            return 'world'
        if allow_realm and self.in_realm() and self.in_team()[0]:
            return 'realm'

    def restart_in_realm(self):
        state = self.wait_until(self.realm_restart_state, time_out=30)
        for _ in range(2):
            if state != 'realm':
                break
            self.send_key('esc', after_sleep=0.5)
            state = self.wait_until(lambda: self.realm_restart_state(allow_realm=False), time_out=10)
            if not state:
                # Recheck a fresh frame after a missed prompt or reconnect.
                state = self.wait_until(self.realm_restart_state, time_out=30)
        if not state or state in ('world', 'realm'):
            raise RealmRestartError(self.tr('Could not verify the Rechallenge button. Stopped.'))
        self.click(state, after_sleep=1)
        try:
            self.wait_in_team_and_world(time_out=120)
        except WaitFailedException as exc:
            raise RealmRestartError(self.tr('Rechallenge did not finish loading. Stopped.')) from exc

    def execute_treasure_hunt(self):
        if not self.in_combat() and self.find_treasure_icon() and self.walk_to_treasure_and_restart():
            self.handle_boss_restart_after_treasure()

    def in_realm_check(self, time_threshold):
        if not self._in_realm and time.time() - self._farm_start_time < time_threshold:
            self._in_realm = self.in_realm()
            if self._in_realm:
                self.init_parameters()
                self.log_info(self.tr('in_realm: {_in_realm}').format(_in_realm=self._in_realm))

    def teleport_to_boss_enabled(self):
        return self._teleport_mode() != 'No'

    def should_reteleport_after_farm_exception(self):
        return self.teleport_to_boss_enabled() and self._teleport_walk_result == 'combat'

    def teleport_to_configured_boss_and_prepare(self):
        self._teleport_walk_result = None
        try:
            is_team = self.teleport_to_configured_boss()
            if is_team:
                walk_result = 'realm'
                self._just_entered_boss_realm = True
            else:
                walk_result = self.walk_after_boss_teleport()
        except Exception as e:
            raise RuntimeError(self.tr('Teleport to boss failed')) from e

        self._teleport_walk_result = walk_result
        self._has_treasure = False
        if walk_result == 'combat':
            self._in_realm = False
            self.treat_as_not_in_realm = True
        elif walk_result == 'realm':
            self._in_realm = True
            self.treat_as_not_in_realm = False
        else:
            raise RuntimeError(self.tr('Teleport to boss failed'))
        self.init_parameters()
        self.log_info(self.tr('teleport_to_boss prepared as {walk_result}').format(walk_result=walk_result))

    def _early_travel_confirm(self):
        if not self.find_one('claim_cancel_button_hcenter_vcenter'):
            return None
        message = ''.join(b.name for b in self.ocr(0.286, 0.438, 0.714, 0.527))
        if re.sub(r'[\s,，?？]', '', message) != '提前到达目标位置可能影响剧情体验是否确认前往':
            return None
        left = self.ocr(0.23, 0.59, 0.45, 0.67)
        right = self.ocr(0.55, 0.59, 0.77, 0.67)
        if len(left) == len(right) == 1 and left[0].name.strip() == '取消' and right[0].name.strip() == '确认':
            return right[0]

    def _wait_book_destination(self, serial_number, structure):
        mode = self._teleport_mode()
        if structure or serial_number != 1 or mode not in ('Weekly Challenge', 'Boss Challenge'):
            return super()._wait_book_destination(serial_number, structure)

        # The first Boss Challenge can load straight into the arena,
        # skipping both the map and the team selection screen.
        direct = mode == 'Boss Challenge'
        features = ['fast_travel_custom', 'gray_teleport', 'remove_custom', *TEAM_SCREEN_FEATURES]

        def destination(check_story):
            if check_story and self._early_travel_confirm():
                return 'story'
            feature = self.find_one(features)
            if feature:
                return feature.name
            if direct and self.in_team()[0]:
                if self.in_realm():
                    return DIRECT_REALM
                if self.in_world():
                    return DIRECT_WORLD

        def wait(check_story):
            return self.wait_until(lambda: destination(check_story), time_out=120 if direct else 10,
                                   settle_time=0.5, raise_if_not_found=True)

        state = wait(check_story=True)
        if state == 'story':
            self.next_frame()
            button = self._early_travel_confirm()
            if button:
                self.click(button, after_sleep=0.6)
            state = wait(check_story=False)
        if state is DIRECT_REALM or state is DIRECT_WORLD:
            return state
        return state in TEAM_SCREEN_FEATURES

    def _open_portrait_tab(self, feature):
        # The tabs stay anchored to the top even below mid-height on 16:10.
        if self.width / self.height >= 16/9 - .01:
            return self.open_boss_book(feature)
        self.sleep(.4)
        scale = self.width / 1920
        y = 658 if feature == 'zhange' else 529
        self.click(round(460 * scale), round(y * scale), name=feature, after_sleep=2)

    def teleport_to_configured_boss(self):
        teleport_to_boss = self._teleport_mode()
        self.ensure_main(time_out=180)
        structure = None
        if teleport_to_boss == 'Weekly Challenge':
            feature = 'zhange'
            serial_number = self.config.get('Which Weekly Boss to Teleport', 1)
            total_number = self.total_weekly_number
        elif teleport_to_boss == 'Boss Challenge':
            feature = 'qiangdi'
            serial_number = self.config.get('Which Boss Challenge to Teleport', 1)
            total_number = self.total_boss_number
        elif teleport_to_boss == 'Special Nightmare':
            feature = 'mengyan'
            serial_number = self.config.get('Which Special Nightmare to Teleport', 1)
            structure = self.nightmare_structure
            total_number = sum(structure)
        else:
            raise RuntimeError(self.tr('Unknown Teleport to Boss config: {teleport_to_boss}').format(teleport_to_boss=teleport_to_boss))

        label = self._portrait_target[2] if self._portrait_target else serial_number
        self.info_set('Teleport to Boss', f'{teleport_to_boss} {label}')
        self.openF2Book('gray_book_boss')
        # special nightmares are listed after the nightmare nests
        book_serial = serial_number + sum(structure[:-1]) if structure else serial_number
        if self._portrait_target:
            mode, code, name, sample = self._portrait_target
            self._open_portrait_tab(feature)
            button = boss_picker.BossRows.select(self, mode, name, sample)
            self.draw_boxes(boxes=button, color='red')
            self.click(button, after_sleep=.8)
            is_team = self._wait_book_destination(code, structure)
        else:
            self.open_boss_book(feature)
            is_team = self.click_on_book_target(book_serial, total_number, structure)
        if is_team is DIRECT_WORLD:
            self.realm_entry_at_heal_point = False
            return False
        if is_team is DIRECT_REALM:
            return True
        if is_team:
            if teleport_to_boss == 'Weekly Challenge':
                self.click_configured_boss_level()
                self.click_solo_challenge()
            self.click_team_challenge()
        else:
            self.realm_entry_at_heal_point = False  # 传送到 boss 附近再走进本, 退本不会回到信标
            self.wait_click_travel()
        self.wait_in_team_and_world(time_out=120)
        self.sleep(2)
        return is_team

    def walk_after_boss_teleport(self):
        self.log_info(self.tr('walk after boss teleport until combat or F'))
        result = self.walk_until_f_or_combat(time_out=20)
        if result == 'combat':
            return 'combat'
        if result == 'f':
            self.enter_configured_boss_realm_from_f()
            return 'realm'
        raise RuntimeError(self.tr('Teleport to boss failed'))

    def walk_until_f_or_combat(self, direction='w', time_out=20):
        if self.wait_until(lambda: self.in_combat(target=True) or self.in_combat() or self.find_f_with_text(),
                           time_out=1.5, raise_if_not_found=False):
            if self.in_combat(target=True) or self.in_combat():
                return 'combat'
            return 'f'

        self.middle_click(after_sleep=0.2)
        self.send_key_down(direction)
        self.sleep(0.1)
        self.mouse_down(key='right')
        start = time.time()
        try:
            while time.time() - start < time_out:
                if self.in_combat(target=True) or self.in_combat():
                    return 'combat'
                if self.find_f_with_text():
                    return 'f'
                self.middle_click(interval=0.5)
                self.sleep(0.02)
        finally:
            self.send_key_up(direction)
            self.sleep(0.1)
            self.mouse_up(key='right')
        raise RuntimeError(self.tr('Teleport to boss failed: can not walk to combat or F'))

    def enter_configured_boss_realm_from_f(self):
        if not self.wait_until(self.find_f_with_text, time_out=2, raise_if_not_found=False):
            raise RuntimeError(self.tr('Teleport to boss failed: can not find F before entering realm'))
        self.send_key('f', after_sleep=3)
        self.click_configured_boss_level()
        self.sleep(1)
        self.click_solo_challenge()
        self.click(0.908, 0.919, after_sleep=5)
        self.wait_in_team_and_world(time_out=120)
        self._in_realm = True
        self.treat_as_not_in_realm = False
        self._has_treasure = False
        self._just_entered_boss_realm = True
        self.init_parameters()

    def click_configured_boss_level(self):
        boss_level = str(self.config.get('Boss Level', '80'))
        level_boxes = self.wait_ocr(0.030, 0.113, 0.323, 0.660, match=re.compile(re.escape(boss_level)),
                                    raise_if_not_found=True, time_out=10, settle_time=1)
        if isinstance(level_boxes, list):
            level_box = level_boxes[0] if level_boxes else None
        else:
            level_box = level_boxes
        if not level_box:
            raise RuntimeError(self.tr('Can not find boss level {boss_level}').format(boss_level=boss_level))
        self.click_box(level_box)

    def click_solo_challenge(self):
        self.click(0.880, 0.911, after_sleep=2)
        # 结晶波片(含备用)不足时, 进队伍界面前会弹「无法获取奖励, 是否继续进入」;
        # 勾选本次登录不再提示并确认, 刷声骸不需要领奖励. 弹窗点击后立即出现, 不弹时只多等 1 秒
        self.wait_click_skip_dialog_confirm(time_out=1)

    def handle_boss_restart_after_treasure(self):
        self._has_treasure = True
        self.log_info(self.tr('_has_treasure = True'))
        if self.teleport_to_boss_enabled() and self._in_realm:
            self.enter_configured_boss_realm_from_f()
        else:
            self.scroll_and_click_buttons()

    def manage_boss_parameters(self):
        boss = self._boss_profile()
        if boss in ('Sentry Construct', 'Lioness of Glory', 'Fallacy of No Return'):
            self.combat_wait_time = self.config.get("Combat Wait Time", 0) or 5
        elif boss in ('Hyvatia'):
            self.combat_wait_time = self.config.get("Combat Wait Time", 0) or 7
        else:
            self.combat_wait_time = self.config.get("Combat Wait Time", 0)
        if boss in ('Lady of the Sea'):
            self.log_debug('manage_boss_parameters Lady of the Sea')
            self._in_realm = True
        self.bypass_end_wait = boss in ('Fenrico', 'Fallacy of No Return', 'Lady of the Sea',
                                        'Nameless Explorer')
        self.treat_as_not_in_realm = boss in ('Nightmare: Hecate')
        self.log_info(
            self.tr('profile: {boss} {settings}').format(boss=boss, settings={'combat_wait_time': self.combat_wait_time, 'bypass_end_wait': self.bypass_end_wait, 'treat_as_not_in_realm': self.treat_as_not_in_realm})
        )

    def manage_boss_interactions(self):
        if self.in_combat():
            return
        boss = self._boss_profile()
        if boss != 'Other':
            if boss in ('Lorelei'):
                night_elapsed = time.time() - self.last_night_change
                self.log_info(self.tr('Night elapsed: {night_elapsed:.1f}s').format(night_elapsed=night_elapsed))
                if night_elapsed > 660:
                    self.change_time_to_night()
                    self.last_night_change = time.time()
            if boss in ('Fallacy of No Return'):
                if not self.find_f_with_text():
                    self.teleport_to_nearest_boss()
                    self.send_key('d', down_time=0.25, after_sleep=0.5)
                    self.send_key('w', after_sleep=0.5)
                if self.walk_until_f(time_out=20, check_combat=True, running=True):
                    self.scroll_and_click_buttons()
                self.wait_until(self.in_combat, raise_if_not_found=False, time_out=300)
            if boss in ('Fenrico') and not self._in_realm:
                while self.find_f_with_text():
                    self.sleep(1)
                    self.incr_drop(self.pick_echo())
                try:
                    self.teleport_to_nearest_boss()
                    self.sleep(2)
                except Exception:
                    self.log_info(self.tr('Fenrico teleport_to_nearest_boss failed'))
                    self.ensure_main()
                self.run_until(lambda: self.find_treasure_icon() or self.in_combat() or self.find_f_with_text(), 'w',
                               time_out=5, target=True)
                self.execute_treasure_hunt()
                self.wait_until(self.in_combat, raise_if_not_found=False, time_out=300)
            if boss in ('Lady of the Sea'):
                self.log_debug('manage_boss_interactions Lady of the Sea')
                self._in_realm = True
                if not self.in_world():
                    self.log_debug('manage_boss_interactions Lady of the Sea not self.in_world()')
                    self.send_key('esc', after_sleep=0.5)
                    self.wait_click_feature(
                        ['confirm_btn_hcenter_vcenter', 'confirm_btn_highlight_hcenter_vcenter'],
                        relative_x=-1, raise_if_not_found=True,
                        post_action=lambda: self.send_key('esc', after_sleep=1),
                        settle_time=1)
                    self.sleep(2)
                    self.wait_in_team_and_world(time_out=120)
                    self.sleep(2)
                if self.in_world():
                    self.log_debug('manage_boss_interactions Lady of the Sea self.in_world()')
                    self.pick_f()
                    self.sleep(2)
                    self.wait_in_team_and_world(time_out=120)
                    self.sleep(2)
                    self.wait_until(self.in_combat, raise_if_not_found=False, time_out=10)
            if boss == 'Nameless Explorer':
                # 无铭探索者无主动攻击欲望，重新挑战后需主动靠近触发战斗
                self._handle_unnamed_explorer()
            if boss not in self.boss_list:
                logger.warning(f'unknown boss profile {boss}, run as Other')

    def _explorer_state(self, *, after_restart=False):
        if self.in_combat():
            return 'combat'
        if not self.in_team()[0]:
            return None
        # The reward objective can remain visible after the F prompt disappears.
        if self.find_treasure_icon() or self.ocr(
                0, 0.22, 0.30, 0.32, match=re.compile(r'领取奖励|領取獎勵|Claim Rewards?', re.I)):
            return None if after_restart else 'reward'
        if self.is_boss() or self.ocr(
                0.28, 0, 0.72, 0.085,
                match=re.compile(r'无铭探索者|無銘探索者|Nameless Explorer|名もない探索者|이름없는 탐색자', re.I)):
            return 'spawn'

    def _handle_unnamed_explorer(self):
        # The same profile also has an overworld encounter. Keep its map
        # navigation separate from the F2 arena, including during loading.
        if not self._in_realm and self.in_world():
            self._approach_overworld_explorer()
            return
        # Reaching a chest or pressing F does not restart the F2 challenge.
        state = self._explorer_state() or self.wait_until(self._explorer_state, time_out=15)
        if state == 'reward':
            self.restart_in_realm()
            state = self.wait_until(lambda: self._explorer_state(after_restart=True), time_out=30)
        if state == 'combat':
            return
        # This boss can stay passive until approached. Never navigate the
        # overworld map from the arena, even if the approach fails.
        if state != 'spawn' or not self.run_until(self.in_combat, 'w', time_out=8, running=True, target=True):
            raise RealmRestartError(self.tr('boss not found'))

    def _approach_overworld_explorer(self):
        # 尝试走向宝箱图标并点击重新挑战
        if self.find_treasure_icon() or self.find_f_with_text():
            if self.walk_to_treasure_and_restart():
                self._has_treasure = True
            self.scroll_and_click_buttons()
        # 重新挑战后等待1秒让场景加载
        self.sleep(1)
        if not self.in_combat():
            if not self._has_treasure:
                self.teleport_to_nearest_boss()
                self.run_until(lambda: self.in_combat() or self.find_treasure_icon(), 'w', time_out=12, running=True,
                               target=True)
            else:
                # 无铭探索者重新挑战后，boss在前方一段距离处刷新，需主动向前跑靠近触发战斗
                self.run_until(lambda: self.in_combat(), 'w', time_out=8, running=True, target=True)
                if not self.in_combat():
                    # 向前跑仍未触发战斗，回退到小地图导航
                    self.go_to_boss_minimap(time_out=10)
            self.execute_treasure_hunt()
        # 等待进入战斗，无铭探索者可能需要更长时间
        self.wait_until(
            self.in_combat, raise_if_not_found=False, time_out=10
        )

    def init_parameters(self):
        self.target_enemy_time_out = 3 if self._in_realm else 1.2
        self.switch_char_time_out = 5 if self._in_realm else 3
        self.yolo_threshold = 0.25 if self._in_realm else 0.65
        self.yolo_time_out = 12 if self._in_realm else 4

    def go_to_boss_minimap(self, threshold=0.5, time_out=15):
        start_time = time.time()
        current_direction = None
        current_adjust = None
        self.center_camera()
        while time.time() - start_time < time_out:
            self.sleep(0.01)
            if self.in_combat(target=True):
                break
            angle = self.get_mini_map_turn_angle('boss_check_mark_minimap', threshold=threshold, x_offset=-1,
                                                 y_offset=1)
            if angle is None:
                angle = 0
            current_direction, current_adjust, should_continue = self._navigate_based_on_angle(
                angle, current_direction, current_adjust
            )
            if should_continue:
                continue

        self._stop_movement(current_direction)
        if not self.in_combat(target=True):
            self.teleport_to_nearest_boss()
            self.sleep(0.5)
            self.run_until(lambda: self.in_combat() or self.find_treasure_icon(), 'w', time_out=12, running=True,
                           target=True)

    def find_boss_check_mark(self):
        box = self.find_best_match_in_box(self.box_of_screen(0.3, 0.3, 0.7, 0.7),
                                          ['boss_check_mark'], threshold=0.8)
        if not box:
            boss_template = self.get_feature_by_name('boss_no_check_mark')
            original_mat = boss_template.mat
            (h, w) = boss_template.mat.shape[:2]
            center = (w // 2, h // 2)
            targets = []
            for angle in range(0, 270, 90):
                # Rotate the template image
                rotation_matrix = cv2.getRotationMatrix2D(center, -angle, 1.0)
                template = cv2.warpAffine(original_mat, rotation_matrix, (w, h))
                boxes = self.find_feature(box=self.box_of_screen(0.3, 0.3, 0.7, 0.7), template=template, threshold=0.7)
                targets.extend(boxes)
                box = max(targets, key=lambda box: box.confidence, default=None)
            if box is None:
                raise Exception(self.tr('boss not found'))
        return box

    def teleport_to_nearest_boss(self):
        if self.aim_boss is not None:
            self.log_info(self.tr('teleport_to_nearest_boss {aim_boss}').format(aim_boss=self.aim_boss))
            self.ensure_main(time_out=180)
            self.openF2Book("gray_book_all_monsters")
            self.click(0.13, 0.14, after_sleep=0.5)
            self.input_text(self.aim_boss)
            self.click(0.39, 0.13, after_sleep=0.5)
            self.click(0.13, 0.24, after_sleep=0.5)
            self.click(0.89, 0.92, after_sleep=1)
            self.click(0.89, 0.92)
            self.wait_in_team_and_world(time_out=30, raise_if_not_found=False)
            return
        self.send_key('m', after_sleep=2)

        boss = self._boss_profile()
        if boss == 'Nameless Explorer':
            self.click(0.06, 0.50, after_sleep=0.5)  # 无铭探索者图标在上层地图，切换到上层

        box = self.find_boss_check_mark()

        self.log_info(self.tr('teleport_to_nearest_boss {box}').format(box=box))
        if box:
            self.click_box(box)
            self.wait_click_travel()
            self.wait_in_team_and_world(time_out=30)

    def click_boss_octagon(self):
        # === 1. 读取图像 ===
        img = self.box_of_screen(0.3, 0.3, 0.7, 0.7).crop_frame(self.frame)

        # === 2. 提取白色部分（白边）===
        lower_white, upper_white = color_range_to_bound(white_color)
        mask = cv2.inRange(img, lower_white, upper_white)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))

        # 2. 找轮廓
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        # 3. 生成理想梯形轮廓（用于形状比对）
        h, w = self.frame.shape[:2]

        # 缩放比例
        scale_x = w / 2560
        scale_y = h / 1440

        # 原梯形轮廓
        trapezoid = np.array([
            [35, 0], [0, 35], [92, 36], [56, 0]
        ], np.int32).reshape((-1, 1, 2))

        # 等比例缩放
        trapezoid_scaled = np.zeros_like(trapezoid, dtype=np.int32)
        trapezoid_scaled[:, 0, 0] = (trapezoid[:, 0, 0] * scale_x).astype(np.int32)
        trapezoid_scaled[:, 0, 1] = (trapezoid[:, 0, 1] * scale_y).astype(np.int32)

        # 定义匹配阈值
        best_mat = None
        best_match = None
        best_ratio = 0

        for cnt in contours:
            cnt = cv2.convexHull(cnt)
            x, y, _, _ = cv2.boundingRect(cnt)
            for dx in range(-10, 11, 2):
                for dy in range(-10, 11, 2):
                    shifted = trapezoid_scaled + [x + dx, y + dy]
                    area_i, mat_i = cv2.intersectConvexConvex(cnt.astype(np.float32), shifted.astype(np.float32))
                    ratio = area_i / cv2.contourArea(trapezoid_scaled)
                    if ratio > best_ratio:
                        best_ratio = ratio
                        best_match = cnt
                        best_mat = mat_i

        # # 画出匹配到的轮廓
        # if best_match is not None:
        #     cv2.polylines(img, [best_match], isClosed=False, color=(0,255,0), thickness=2)

        # if best_mat is not None and len(best_mat) > 0:
        #     best_mat = best_mat.astype(np.int32)
        #     cv2.polylines(img, [best_mat], isClosed=False, color=(255,0,0), thickness=2)

        # # 显示结果
        # print(f'Best match ratio: {best_ratio:.2f}')
        # cv2.imshow("mask", mask)
        # cv2.imshow("Matched", img)
        # cv2.waitKey(1)

        # 点击轮廓中心
        if best_match is None:
            raise RuntimeError(self.tr('Can not find the boss octagon on map'))

        x0, y0 = self.width_of_screen(0.3), self.height_of_screen(0.3)
        x, y, w, h = cv2.boundingRect(best_match)
        cx = x0 + x + w // 2
        cy = y0 + y + h // 2
        self.click(cx, cy, after_sleep=1)

    def teleport_to_octagon_boss(self):
        """传送到八边形Boss图标。"""
        self.log_info(self.tr('click m to open the map'))
        self.send_key('m', after_sleep=2)

        self.click_boss_octagon()
        travel = self.wait_feature('gray_teleport', raise_if_not_found=True, time_out=3)
        if not travel:
            pop_up = self.find_feature('map_way_point', box='map_way_point_pop_up_box')
            if pop_up:
                self.click(pop_up, after_sleep=1)
                travel = self.wait_feature('gray_teleport', raise_if_not_found=True, time_out=3)
        if not travel:
            raise RuntimeError(self.tr('Can not find the travel button'))
        self.click_box(travel, relative_x=1.5)
        self.wait_in_team_and_world(time_out=20)
        self.sleep(2)

    def scroll_and_click_buttons(self):
        self.sleep(0.2)
        start = time.time()
        if self._has_treasure and not self.find_f_with_text():
            self.scroll_relative(0.5, 0.5, 1)
            self.sleep(0.2)
        while self.find_f_with_text() and not self.in_combat() and time.time() - start < 5:
            self.log_info(self.tr('scroll_and_click_buttons'))
            self.scroll_relative(0.5, 0.5, 1)
            self.sleep(0.2)
            self.send_key('f')
            if self.handle_claim_button():
                self._has_treasure = True

    def walk_to_treasure_and_restart(self):
        if self.find_treasure_icon():
            self.walk_to_box(self.find_treasure_icon, end_condition=self.find_f_with_text, y_offset=0.1)
            return True

    def choose_level(self, start):
        y = 0.17
        x = 0.15
        distance = 0.08

        logger.info(f'choose level {start}')
        self.click_relative(x, y + (start - 1) * distance)
        self.sleep(0.5)

        self.wait_click_feature('gray_button_challenge', raise_if_not_found=True,
                                click_after_delay=0.5)
        self.wait_click_feature('gray_confirm_exit_button', relative_x=-1, raise_if_not_found=False,
                                time_out=3, click_after_delay=0.5, threshold=0.8)
        self.wait_click_feature('gray_start_battle', relative_x=-1, raise_if_not_found=True,
                                click_after_delay=0.5, threshold=0.8)

    def _boss_name_matches(self, texts):
        if not texts:
            return 0
        matches = 0
        for value in (getattr(self, 'boss_dict', None) or {}).values():
            pattern = value.get('name')
            if not pattern:
                continue
            regex = pattern if hasattr(pattern, 'search') else re.compile(pattern, re.IGNORECASE)
            if find_boxes_by_name(texts, regex):
                matches += 1
        return matches

    def ocr_boss_name(self, box):
        """Read the boss name, retrying the crop inverted when the normal pass drops it."""
        try:
            texts = self.ocr(box=box, target_height=540, name='boss_lv_text') or []
        except (TaskDisabledException, FinishedException):
            raise
        except Exception as error:
            logger.debug(f'boss name OCR failed: {error}')
            texts = []
        if self._boss_name_matches(texts):
            return texts
        try:
            inverted = self.ocr(box=box, target_height=540, name='boss_lv_text',
                                frame_processor=invert_for_ocr) or []
        except (TaskDisabledException, FinishedException):
            raise
        except Exception as error:
            logger.debug(f'boss name inverted OCR failed: {error}')
            return texts
        if self._boss_name_matches(inverted):
            logger.info('boss name OCR: inverted pass recovered the boss name')
            return inverted
        return texts

    def check_boss_name(self):
        # self.combat_wait_time = self.config.get("Combat Wait Time", 0)
        # self.set_night = self.config.get('Change Time to Night')
        if self.game_lang != 'zh_CN':
            return
        texts = self.ocr_boss_name(self.box_of_screen(
            1269 / 3840, 10 / 2160, 2533 / 3840, 140 / 2160, hcenter=True))
        for key, value in self.boss_dict.items():
            s = value.get('name')
            fps_text = find_boxes_by_name(texts, re.compile(s, re.IGNORECASE))
            if fps_text:
                self.aim_boss = key
                # if value.get('set_combat_wait'):
                #     self.combat_wait_time = value.get('set_combat_wait')
                # if value.get('set_night'):
                #     self.set_night = True
                break
        if self.aim_boss is not None:
            logger.info(f'combat with {self.aim_boss}')
        else:
            logger.info(f"boss_string is {find_boxes_by_name(texts, [re.compile(r'(?i)^L[Vv].*')])}")


from ok import run_task
from config import config

if __name__ == "__main__":
    run_task(config, task=FarmEchoTask, debug=True)
