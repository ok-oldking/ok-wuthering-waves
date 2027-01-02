import re


from ok import Logger, TaskDisabledException
from src.Labels import Labels
from src.task import guide_targets as guide
from src.task.CultivationTask import CultivationTask
from src.task.FarmEchoTask import FarmEchoTask
from src.task.ForgeryTask import ForgeryTask
from src.task.GardenTask import GardenTask
from src.task.MergeEchoTask import MergeEchoTask
from src.task.NightmareNestTask import NightmareNestTask
from src.task.TacetTask import TacetTask
from src.task.SimulationTask import SimulationTask
from src.task.WWOneTimeTask import WWOneTimeTask
from src.task.BaseCombatTask import BaseCombatTask
from src.task.BaseWWTask import CONTINUE_PROMPT_PATTERN, NOTIFICATION_RED
from src.task.EchoBoxMixin import EchoBoxMixin
from src.task.WeeklyBossDay import (
    WEEKLY_OVERRIDE_ENABLED, WEEKLY_OVERRIDE_DAYS, WEEKLY_OVERRIDE_BOSS,
    WEEKLY_OVERRIDE_RUNS, WEEKLY_OVERRIDE_LEVEL, WEEKDAY_NAMES,
    is_override_day, parse_runs, parse_level, resolve_weekly_boss_index,
    run_weekly_boss_day, weekly_boss_names,
)
from src.task.task_icons import task_icon

logger = Logger.get_logger(__name__)

BATTLE_PASS_TITLE = re.compile(r'^(?:先[约約][电電][台臺]|Pioneer\s*Podcast|先駆ラジオ)$', re.I)
BATTLE_PASS_UNLOCK = re.compile(r'^(?:立即解[锁鎖]|Unlock Now)$', re.I)
BATTLE_PASS_CONFIRM = re.compile(r'^(?:确定|確定|Confirm|OK)$', re.I)
CHECK_WEEKLY_GARDEN = 'Check Weekly Garden'
AUTO_FARM_NIGHTMARE_NEST = 'Auto Farm all Nightmare Nest'
MERGE_ECHO_IF_DISCARDED_OVER_1000 = 'Merge Echo If discarded > 1000'
TELEPORT_AND_FARM_4C_ECHO = 'Teleport and Farm 4C Echo'
ADDITIONAL_TASKS = 'Additional Tasks to Run After Daily Task'
USE_ECHO_BOX_FOR_DAILY = 'Use Echo Box for Daily Echo'
CULTIVATION_TARGET = 'Cultivation Target'
CLAIM_VERSION_REWARDS = 'Claim Version Rewards'

EVENTS_HEADER = re.compile(r'^(推荐活动|推薦活動|Featured Events|Recommended Events|Events)$', re.I)
GIFT_EVENT = re.compile(r'赠礼|贈禮|签到|簽到|献礼|獻禮|\b(?:gifts?|check[ -]?in|log[ -]?in)\b', re.I)
CLAIM_CARD = re.compile(r'^(可[领領]取|Claimable|Claim)$', re.I)
CHECK_IN_STATE = re.compile(r'^(?:[待已](?:签到|簽到|[领領]取)|Claimed|Locked|Not Claimed)$', re.I)
CLAIM_GIFT = re.compile(r'^(?:(?:免费|免費|全部|可)?[领領]取(?:[奖獎][励勵])?|Claim(?: All| Rewards?)?)$', re.I)
GIFT_RESTRICTIONS = re.compile(r'购买|購買|消耗|充值|自选|自選|兑换|兌換|purchase|spend|select one|exchange', re.I)
REWARD_POPUP = re.compile(r'^(?:获得|獲得|获得物品|獲得物品|获得奖励|獲得獎勵|Items Obtained|Rewards Obtained)$', re.I)


class DailyTask(EchoBoxMixin, WWOneTimeTask, BaseCombatTask):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "📅 Daily Task"
        self.icon = task_icon('daily')
        self.group_name = 'Daily Activities'
        self.group_icon = task_icon('category-daily')
        self.support_schedule_task = True
        self.support_tasks = ["Tacet Suppression", "Forgery Challenge", "Simulation Challenge", CULTIVATION_TARGET]
        self.default_config = {
            CLAIM_VERSION_REWARDS: True,
            'Which to Farm': self.support_tasks[0],
            'Which Tacet Suppression to Farm': 1,  # starts with 1
            'Which Forgery Challenge to Farm': 1,  # starts with 1
            'Material Selection': 'Shell Credit',
            'Farm Nightmare Nest for Daily Echo': True,
            USE_ECHO_BOX_FOR_DAILY: False,
            ADDITIONAL_TASKS: [CHECK_WEEKLY_GARDEN],
            WEEKLY_OVERRIDE_ENABLED: False,
            WEEKLY_OVERRIDE_DAYS: [],
            WEEKLY_OVERRIDE_BOSS: weekly_boss_names()[0],
            WEEKLY_OVERRIDE_RUNS: 3,
            WEEKLY_OVERRIDE_LEVEL: '80',
        }
        self.config_description = {
            CLAIM_VERSION_REWARDS: 'Check event gifts and collect all mail attachments at the start of each run.',
            'Which Tacet Suppression to Farm': 'The Tacet Suppression number in the F2 list.',
            'Which Forgery Challenge to Farm': 'The Forgery Challenge number in the F2 list.',
            'Which to Farm': 'Cultivation Target follows the Guidebook cultivation target and the '
                             'Cultivation Resource Farm task settings (Simplified Chinese, 16:9).',
            'Material Selection': 'Resonator EXP / Weapon EXP / Shell Credit',
            'Farm Nightmare Nest for Daily Echo': 'Farm 1 Echo from Nightmare Nest to complete Daily Task when needed.',
            USE_ECHO_BOX_FOR_DAILY: 'When needed, use an Echo box from the Bag to obtain an Echo and complete daily activities.',
            ADDITIONAL_TASKS: 'Nightmare Nest runs after stamina farming. If Tacet Suppression yielded rewards, '
                              'daily rewards are claimed before Nightmare Nest.',
            WEEKLY_OVERRIDE_ENABLED: 'On selected weekdays, skip stamina farming and regular daily activity tasks; '
                                      'instead clear the selected Weekly Challenge boss and claim rewards. '
                                      'Weekdays follow this computer\'s local time and switch at 04:00; '
                                      'if the computer time zone differs from the game server, the override can '
                                      'run on the wrong day.',
            WEEKLY_OVERRIDE_DAYS: 'Weekdays that use the Weekly Boss override; multiple days can be selected. '
                                  'Uses computer local time; the day switches at 04:00.',
            WEEKLY_OVERRIDE_BOSS: 'Weekly Challenge boss to clear on override days.',
            WEEKLY_OVERRIDE_RUNS: 'Number of Weekly Challenge runs and reward claims (default 3).',
            WEEKLY_OVERRIDE_LEVEL: 'Weekly Challenge boss level.',
        }
        material_option_list = ['Resonator EXP', 'Weapon EXP', 'Shell Credit']
        self.config_type = {
            'Which to Farm': {
                'type': "drop_down",
                'options': self.support_tasks,
                'sub_configs': {
                    'Tacet Suppression': ['Which Tacet Suppression to Farm'],
                    'Forgery Challenge': ['Which Forgery Challenge to Farm'],
                    'Simulation Challenge': [
                        'Material Selection'],
                    CULTIVATION_TARGET: [],
                }
            },
            'Material Selection': {
                'type': 'drop_down',
                'options': material_option_list
            },
            ADDITIONAL_TASKS: {
                'type': 'multi_selection',
                'options': [
                    CHECK_WEEKLY_GARDEN,
                    AUTO_FARM_NIGHTMARE_NEST,
                    MERGE_ECHO_IF_DISCARDED_OVER_1000,
                    TELEPORT_AND_FARM_4C_ECHO,
                ],
            },
            WEEKLY_OVERRIDE_ENABLED: {
                'sub_configs': {
                    True: [
                        WEEKLY_OVERRIDE_DAYS, WEEKLY_OVERRIDE_BOSS,
                        WEEKLY_OVERRIDE_RUNS, WEEKLY_OVERRIDE_LEVEL,
                    ],
                },
            },
            WEEKLY_OVERRIDE_DAYS: {
                'type': 'multi_selection',
                'options': list(WEEKDAY_NAMES),
            },
            WEEKLY_OVERRIDE_BOSS: {
                'type': 'drop_down',
                'options': weekly_boss_names(),
            },
            WEEKLY_OVERRIDE_RUNS: {'min': 1, 'max': 9},
            WEEKLY_OVERRIDE_LEVEL: {
                'type': 'drop_down',
                'options': ['50', '60', '70', '80', '90'],
            },
        }
        self.add_exit_after_config()
        self.description = "Login, claim monthly card, farm echo, and claim daily reward"

    def post_init(self):
        super().post_init()
        guide.install_target_editor(self)

    def run(self):
        self.validate_additional_tasks()

        WWOneTimeTask.run(self)
        self.logged_in = False
        self.ensure_main(time_out=180)
        self.leave_realm_after_login()
        self.redeem_codes_once()
        version_rewards = self.config.get(CLAIM_VERSION_REWARDS, True)
        if version_rewards:
            self.claim_version_rewards()

        weekly_override = is_override_day(self.config)
        if weekly_override:
            result = self.run_weekly_boss_day_override()
            if not result.complete:
                weekly_override = False
        if not weekly_override:
            self.run_regular_daily()

        if not version_rewards:
            self.claim_mail()
        self.sleep(1)
        battle_pass_opened = self.claim_battle_pass()
        self.run_additional_tasks()
        if not weekly_override and self.config.get(USE_ECHO_BOX_FOR_DAILY, False):
            self.complete_daily_with_echo_box()
        if battle_pass_opened:
            self.log_info(self.tr('Daily Task Completed'), notify=True)
        else:
            self.log_warning(self.tr('Daily tasks finished. Battle Pass rewards skipped because the page was not detected.'),
                             notify=True)

    def run_regular_daily(self):
        used_stamina, daily_reward_ready = self.open_daily()
        need_stamina = not daily_reward_ready and used_stamina < 180
        target = self.config.get('Which to Farm', self.support_tasks[0])
        additional_tasks = self.config.get(ADDITIONAL_TASKS) or []
        farm_all_nests = AUTO_FARM_NIGHTMARE_NEST in additional_tasks
        cultivation_task = None
        if target == CULTIVATION_TARGET:
            # Check the game language, independent of the OK-WW interface language.
            simplified = self.game_lang == 'zh_CN'
            if simplified:
                cultivation_task = self.get_task_by_class(CultivationTask)
            if cultivation_task is None:
                if simplified:
                    message = self.tr('Cultivation Target was not loaded. Farming Tacet Suppression instead.')
                else:
                    message = self.tr('Could not detect Simplified Chinese from the game window title. '
                                      'Check the game language and restart the game. Farming Tacet Suppression instead.')
                self.log_info(message, notify=True)
                target = self.support_tasks[0]
        farm_daily_echo = (
            self.config.get('Farm Nightmare Nest for Daily Echo')
            and not daily_reward_ready
            and target != self.support_tasks[0]
            # The cultivation target already clears its echo set Nightmare Nest when it runs.
            and not (cultivation_task and need_stamina and cultivation_task.nightmare_enabled())
        )

        tacet_farmed = False
        if need_stamina:
            if target == self.support_tasks[0]:
                spent = self.get_task_by_class(TacetTask).farm_tacet(
                    daily=True, used_stamina=used_stamina, config=self.config)
                tacet_farmed = spent > 0
            elif target == CULTIVATION_TARGET:
                try:
                    spent = cultivation_task.farm_cultivation(daily=True, used_stamina=used_stamina)
                    tacet_farmed = spent > 0
                except TaskDisabledException:
                    raise
                except Exception as e:
                    self.log_error(self.tr('CultivationTask Failed'), e)
                    self.ensure_main(time_out=180)
            elif target == self.support_tasks[1]:
                self.get_task_by_class(ForgeryTask).farm_forgery(daily=True, used_stamina=used_stamina,
                                                                 config=self.config)
            else:
                self.get_task_by_class(SimulationTask).farm_simulation(daily=True, used_stamina=used_stamina,
                                                                       config=self.config)
            self.sleep(4)

        if tacet_farmed:
            self.claim_daily()

        if farm_all_nests or farm_daily_echo:
            nightmare_task = self.get_task_by_class(NightmareNestTask)
            try:
                if not tacet_farmed:
                    # Keep the guidebook open for the daily reward claim.
                    nightmare_task.ensure_main = lambda *args, **kwargs: None
                if farm_all_nests:
                    self.log_debug('Auto Farm all Nightmare Nest')
                    self.run_task_by_class(NightmareNestTask)
                else:
                    self.log_debug('Farm Nightmare Nest for Daily Echo')
                    nightmare_task.run_capture_mode()
            except TaskDisabledException:
                raise
            except Exception as e:
                self.log_error(self.tr('NightmareNestTask Failed'), e)
                self.screenshot('NightmareNestTask')
                self.ensure_main(time_out=180)
            finally:
                if not tacet_farmed:
                    nightmare_task.__dict__.pop('ensure_main', None)

        if not tacet_farmed:
            self.claim_daily()

    def run_weekly_boss_day_override(self):
        self.info_set('current task', 'weekly boss day override')
        boss_index = resolve_weekly_boss_index(self.config.get(WEEKLY_OVERRIDE_BOSS))
        runs = parse_runs(self.config.get(WEEKLY_OVERRIDE_RUNS), 3)
        level = parse_level(self.config.get(WEEKLY_OVERRIDE_LEVEL))
        farm_echo_task = self.get_task_by_class(FarmEchoTask)
        if farm_echo_task is None:
            raise RuntimeError(self.tr('Farm Echo Task is not loaded'))
        self.log_info(self.tr('Weekly boss day override: {boss} x {runs}, level {level}').format(
            boss=boss_index, runs=runs, level=level))
        result = run_weekly_boss_day(farm_echo_task, boss_index, runs=runs, level=level)
        self.ensure_main(time_out=120)
        if result.complete:
            self.log_info(
                '战歌重奏日替：已领取 {claimed}/{runs} 次奖励；本次跳过常规体力刷取、日常活跃度任务和声匣补活跃。'.format(
                    claimed=result.claimed, runs=result.runs))
            self.claim_daily()
        else:
            self.log_warning(
                '战歌重奏日替：未全部领奖（完成 {completed}/{runs} 次，已领取 {claimed} 次）；本次不跳过常规体力刷取和日常活跃度任务，继续执行常规日常。'.format(
                    completed=result.completed, runs=result.runs, claimed=result.claimed), notify=True)
        return result

    def complete_daily_with_echo_box(self):
        """原日常领取完成后检查积分，必要时使用一个箱子，成功后复用原领取方法。

        不改变梦魇或体力流程；积分读不清、无箱子或开箱失败时继续后续日常。
        """
        completed = False
        try:
            self._echo_box_step(self.tr('Checking daily activity after claiming rewards'))
            self.open_daily()
            points = self._wait_for_daily_points()
            if points is None:
                self.log_info(self.tr('Could not read daily activity. No Echo box was used.'))
            elif points < 100:
                self.ensure_main()
                if self.use_one_echo_box():
                    self.ensure_main()
                    self.log_info(self.tr('Claiming daily rewards after using one Echo box'))
                    self.claim_daily()
                    completed = True
        except TaskDisabledException:
            raise
        except Exception as error:
            self.log_error(self.tr('Echo box daily completion failed; continuing daily tasks: {error}').format(
                error=error))
            self.screenshot('DailyEcho_box_failed')

        # 满分、读不清和无箱子时也可能停留在清单或背包，结束时恢复主界面。
        # 不使用 finally 恢复页面，确保手动停止后不再操作游戏。
        try:
            self.ensure_main()
        except TaskDisabledException:
            raise
        except Exception as error:
            self.log_error(self.tr('Could not return to the open world after the Echo box step: {error}').format(
                error=error))
            self.screenshot('DailyEcho_return_failed')
        return completed

    def validate_additional_tasks(self):
        additional_tasks = self.config.get(ADDITIONAL_TASKS) or []
        if TELEPORT_AND_FARM_4C_ECHO in additional_tasks:
            farm_echo_task = self.get_task_by_class(FarmEchoTask)
            if farm_echo_task.config.get('Teleport to Boss', 'No') == 'No':
                raise Exception(
                    self.tr(
                        'Teleport and Farm 4C Echo requires "Teleport to Boss" to be enabled in Farm Echo Task.'
                    )
                )
        if AUTO_FARM_NIGHTMARE_NEST in additional_tasks:
            nightmare_task = self.get_task_by_class(NightmareNestTask)
            if not nightmare_task.config.get('Which to Farm'):
                raise Exception(
                    self.tr(
                        'Auto Farm all Nightmare Nest requires at least one "Which to Farm" option.'
                    )
                )
        return True

    def leave_realm_after_login(self, time_out=20):
        """Leave a realm the game logged back into, so the daily starts in the open world.

        ensure_main() sends Esc while the game loads. In a realm that opens the "Leave now?" dialog,
        and right after a login the team HUD is still drawn behind it, so is_main() returns True
        while in_realm() cannot see the realm. The guidebook does not open there (#1802).
        """

        def in_open_world():
            if self.in_world():
                return True
            if self.in_realm():
                self.log_info('Daily Task started inside a realm, leaving it first')
                self.esc_world_confirm()
            elif self.find_one([Labels.confirm_btn_hcenter_vcenter, Labels.confirm_btn_highlight_hcenter_vcenter]):
                self.log_info('a dialog covers the HUD after login, closing it')
                self.back(after_sleep=2)
            return False

        if not self.wait_until(in_open_world, time_out=time_out, raise_if_not_found=False) and not self.in_world():
            self.log_info('world icon not found after login, continuing')

    def run_additional_tasks(self):
        additional_tasks = self.config.get(ADDITIONAL_TASKS) or []
        if CHECK_WEEKLY_GARDEN in additional_tasks:
            self.check_weekly_garden()
        if MERGE_ECHO_IF_DISCARDED_OVER_1000 in additional_tasks:
            self.check_discarded_echo()
        if TELEPORT_AND_FARM_4C_ECHO in additional_tasks:
            self.log_info(self.tr('Daily task completed, start teleport to farm 4C echo'), notify=True)
            self.run_task_by_class(FarmEchoTask)

    def check_weekly_garden(self):
        self.info_set('current task', 'check weekly garden')
        self.log_info(self.tr('check weekly garden'))
        try:
            garden_task = self.get_task_by_class(GardenTask)
            garden_task.open_garden_weekly_page()
            if garden_task.is_weekly_garden_completed():
                self.log_info(self.tr('weekly garden already completed'))
                return
            self.log_info(self.tr('weekly garden not completed, run GardenTask'))
            self.run_task_by_class(GardenTask)
        except TaskDisabledException:
            raise
        except Exception as e:
            self.log_error(self.tr('GardenTask Failed'), e)
            self.screenshot('GardenTask')
            self.ensure_main(time_out=180)

    def check_discarded_echo(self):
        self.info_set('current task', 'check discarded echo')
        self.log_info(self.tr('check discarded echo'))
        merge_echo_task = self.get_task_by_class(MergeEchoTask)
        old_notify_if_not_enough = merge_echo_task.notify_if_not_enough
        try:
            merge_echo_task.notify_if_not_enough = False
            self.run_task_by_class(MergeEchoTask)
        except TaskDisabledException:
            raise
        except Exception as e:
            self.log_error(self.tr('MergeEchoTask Failed'), e)
            self.screenshot('MergeEchoTask')
            self.ensure_main(time_out=180)
        finally:
            merge_echo_task.notify_if_not_enough = old_notify_if_not_enough

    def battle_pass_open(self):
        # A number alone can also appear over the world HUD.
        if self.in_team()[0] or self.in_world():
            return False
        if self.is_browser():
            if self.find_one(Labels.esc_setting):
                return False
            if len(self.ocr(0.048, 0.03, 0.23, 0.095, match=BATTLE_PASS_TITLE)) != 1:
                return False
            # The level badge sits to the left of the XP fraction.
            return len(self.ocr(0.12, 0.17, 0.20, 0.26, match=re.compile(r'^(?:Lv\.?\s*)?\d{1,3}$', re.I))) == 1
        return bool(self.ocr(0.2, 0.13, 0.32, 0.22, match=re.compile(r'\d+')))

    def _terminal_battle_pass(self):
        if not self.find_one(Labels.esc_setting):
            return None
        entries = self.ocr(0.40, 0.20, 0.94, 0.36, match=BATTLE_PASS_TITLE)
        return entries[0] if len(entries) == 1 else None

    def _open_battle_pass(self):
        if self.is_browser():
            # Escape opens the Terminal without holding a browser modifier.
            self.send_key('esc')
            entry = self.wait_until(self._terminal_battle_pass, time_out=5, settle_time=0.3)
            if not entry:
                return False
            # The icon is directly above its caption in the first row.
            self.click(entry.center()[0], round(self.height * 0.19))
        else:
            try:
                self.send_key_down('alt')
                self.sleep(0.05)
                self.click_relative(0.86, 0.05)
            finally:
                self.send_key_up('alt')
        return self.wait_until(self.battle_pass_open, time_out=10, settle_time=1)

    def _battle_pass_reward_button(self):
        # Read a single frame. The paid unlock and free dismissal share a row.
        # With the paid channel unlocked the game skips that prompt and leaves
        # a reward summary that expects a click on its continue text.
        texts = self.ocr(0.16, 0.18, 0.84, 0.96, threshold=0.8)
        if not self.find_boxes(texts, REWARD_POPUP, self.box_of_screen(0.35, 0.19, 0.65, 0.34)):
            return None
        if self.find_boxes(texts, GIFT_RESTRICTIONS):
            return None
        unlock = self.find_boxes(texts, BATTLE_PASS_UNLOCK)
        confirm = self.find_boxes(texts, BATTLE_PASS_CONFIRM)
        if unlock or confirm:
            if len(unlock) != 1 or len(confirm) != 1:
                return None
            if not self.find_boxes(unlock, boundary=self.box_of_screen(0.21, 0.85, 0.46, 0.96)):
                return None
            if self.find_boxes(confirm, boundary=self.box_of_screen(0.54, 0.85, 0.79, 0.96)):
                return confirm[0]
            return None
        prompts = self.find_boxes(texts, CONTINUE_PROMPT_PATTERN,
                                  self.box_of_screen(0.22, 0.82, 0.78, 0.96))
        return prompts[0] if len(prompts) == 1 else None

    def _wait_for_battle_pass_rewards(self):
        confirmed = False

        def page_ready():
            nonlocal confirmed
            if button := self._battle_pass_reward_button():
                if not confirmed:
                    self.click(button, after_sleep=0.5)
                    confirmed = True
                return False
            return self.battle_pass_open()

        return self.wait_until(page_ready, time_out=10, settle_time=1)

    def claim_battle_pass(self):
        self.log_info(self.tr('battle pass'))
        opened = self._open_battle_pass()
        if opened:
            self.click_relative(0.04, 0.3, after_sleep=1)
            self.click_relative(0.68, 0.91, hcenter=True, after_sleep=3)
            self.click_relative(0.04, 0.17, after_sleep=2)
            # Never send the claim coordinate through a dialog left by the first tab.
            opened = self._wait_for_battle_pass_rewards()
            if opened:
                self.click_relative(0.68, 0.91, hcenter=True, after_sleep=2)
                opened = self._wait_for_battle_pass_rewards()
        if not opened:
            self.log_warning(self.tr('Battle Pass page not detected. Skipping rewards.'), screenshot=True)
        self.ensure_main()
        return bool(opened)

    def open_daily(self):
        self.log_info(self.tr('open_daily'))
        self.openF2Book("gray_book_quest")
        self.click(0.17, 0.12, after_sleep=1)
        progress = self.ocr(0.1, 0.1, 0.5, 0.75, match=re.compile(r'^(\d+)/180$'))
        if not progress:
            self.click(0.974, 0.6, after_sleep=1)
            progress = self.ocr(0.1, 0.1, 0.5, 0.75, match=re.compile(r'^(\d+)/180$'))
        if progress:
            current = int(progress[0].name.split('/')[0])
        else:
            current = 0
        self.info_set('current daily progress', current)
        return current, self.get_total_daily_points() >= 100
        # 请注意：如果任务【累计消耗180点结晶波片】已完成，current 也可能为 0，因为翻页后也有可能识别不到已用体力。

    def get_total_daily_points(self):
        # 保留原有整数接口；开箱判断使用严格接口区分有效的 0 与识别失败。
        points = self._read_daily_points()
        points = points if points is not None else 0
        self.info_set('total daily points', points)
        return points

    def _read_daily_points(self):
        """只读取活跃度数字，不包含下方标题与里程碑；识别失败返回 None。"""
        boxes = self.ocr(0.175, 0.82, 0.285, 0.885,
                         match=re.compile(r'^\s*[0-9]{1,3}\s*$'), threshold=0.8)
        if len(boxes) == 1 and re.fullmatch(r'\s*[0-9]{1,3}\s*', boxes[0].name):
            return int(boxes[0].name.strip())
        return None

    def _wait_for_daily_points(self):
        """等待连续两帧一致，用元组保留有效的 0 点。"""
        previous = None

        def read_stable():
            nonlocal previous
            points = self._read_daily_points()
            result = (points,) if points is not None and points == previous else None
            previous = points
            return result

        result = self.wait_until(read_stable, time_out=5, settle_time=0)
        if result is not None:
            self.info_set('total daily points', result[0])
            return result[0]
        return None

    def claim_version_rewards(self):
        self.info_set('current task', 'check version rewards')
        try:
            self.send_key('f1', after_sleep=1.5)
            self.check_event_gifts()
        except TaskDisabledException:
            raise
        except Exception as e:
            self.log_warning(f'Skipping event gifts: {e}')
        self.ensure_main(time_out=20)

        # Version launch gifts and maintenance compensation arrive by mail.
        # Move the usual daily mail collection here on enabled runs.
        try:
            self.claim_mail(only_if_new=True)
        except TaskDisabledException:
            raise
        except Exception as e:
            self.log_warning(f'Skipping version mail: {e}')
            self.ensure_main(time_out=20)

    def check_event_gifts(self):
        # F1 opens the recommended list. Pages overlap, and claiming a gift
        # can remove its notification without removing the event.
        visited = set()
        for _ in range(3):
            texts = self.ocr(log=False)
            if not self.find_boxes(texts, EVENTS_HEADER, self.box_of_screen(0, 0, 0.3, 0.12)):
                return
            sidebar = self.box_of_screen(0.078, 0.12, 0.21, 0.95)
            for event in self.find_boxes(texts, GIFT_EVENT, sidebar):
                if event.name in visited:
                    continue
                visited.add(event.name)
                self.click(event, after_sleep=1.2)
                if not self.claim_event_gift(event.name):
                    return
            # The red overflow arrow jumps to the next group of notifications.
            arrow = self.box_of_screen(0.135, 0.925, 0.153, 0.945)
            if self.calculate_color_percentage(NOTIFICATION_RED, arrow) < 0.25:
                return
            self.click(arrow, after_sleep=1)

    def claim_event_gift(self, name):
        texts = self.ocr(log=False)
        title = self.box_of_screen(0.5, 0.09, 1, 0.25)
        if not any(b.name == name for b in self.find_boxes(texts, boundary=title)):
            return True
        if self.find_boxes(texts, GIFT_RESTRICTIONS, self.box_of_screen(0.22, 0.1, 1, 0.96)):
            return True
        # A check-in card must have sibling day states. A one-off gift has a
        # standalone claim button at the bottom. Never follow previews or links.
        cards = self.box_of_screen(0.5, 0.3, 1, 0.86)
        targets = self.find_boxes(texts, CLAIM_CARD, cards)
        if len(targets) > 1:
            grid = self._check_in_days(name, texts)
            if grid:
                return self._claim_check_in_days(name, grid)
        if not self.find_boxes(texts, CHECK_IN_STATE, cards):
            targets = self.find_boxes(texts, CLAIM_GIFT, self.box_of_screen(0.74, 0.87, 0.98, 0.96))
        if len(targets) != 1:
            return True
        return self._claim_one_gift(name, targets[0])

    def _claim_one_gift(self, name, button):
        self.log_info(f'Claiming event gift: {name}')
        self.click(button, after_sleep=1.5)
        if not self.ocr(0.3, 0.15, 0.7, 0.35, match=REWARD_POPUP, log=False):
            # Stop on an unexpected dialog. Returning to the world will cancel it.
            return False
        self.back(after_sleep=1)
        return True

    def _check_in_days(self, name, texts):
        # Require a complete, numbered CN seven-day grid. The last card spans two columns.
        if not self.find_boxes(texts, EVENTS_HEADER, self.box_of_screen(0, 0, 0.3, 0.12)):
            return
        if len(self.find_boxes(texts, name, self.box_of_screen(0.5, 0.09, 1, 0.25))) != 1:
            return
        if self.find_boxes(texts, GIFT_RESTRICTIONS, self.box_of_screen(0.22, 0.1, 1, 0.96)):
            return
        panel = self.box_of_screen(0.5, 0.3, 1, 0.86)
        labels = self.find_boxes(texts, re.compile(r'^(?:可领取|已领取|待签到)$'), panel)
        digits = self.find_boxes(texts, re.compile(r'^0[1-7]$'), panel)
        if len(labels) != 7 or len(digits) != 7 or self.find_boxes(texts, REWARD_POPUP):
            return
        if self.find_boxes(texts, re.compile('补签|支付|确认|奖励预览'), self.box_of_screen(0.22, 0.1, 1, 0.96)):
            return

        # Match each day to its own label, independent of OCR traversal order.
        def at(box, x, y):
            bx, by = box.center()
            return (box.confidence >= 0.93 and abs(bx / self.width - x) < 0.025
                    and abs(by / self.height - y) < 0.025)

        result = []
        for day in range(7):
            row, col = divmod(day, 4)
            x = 0.568 + col * 0.1094
            number = [b.name for b in digits if at(b, x, 0.346 + row * 0.272)]
            label = [b for b in labels if at(b, x + (0.081 if day == 6 else 0.027), 0.544 + row * 0.272)]
            if number != [f'{day + 1:02}'] or len(label) != 1:
                return
            if result and result[-1].name == '待签到' and label[0].name != '待签到':
                return
            result.append(label[0])
        return result

    def _claim_check_in_days(self, name, grid):
        expected = [box.name for box in grid]
        # One claim per observed day. Never proceed from a stale button or changed page.
        while '可领取' in expected:
            self.next_frame()
            grid = self._check_in_days(name, self.ocr(log=False))
            if not grid or [box.name for box in grid] != expected:
                return False
            day = expected.index('可领取')
            if not self._claim_one_gift(name, grid[day]):
                return False
            expected[day] = '已领取'
            grid = self._check_in_days(name, self.ocr(log=False))
            if not grid or [box.name for box in grid] != expected:
                return False
        return True

    def claim_daily(self):
        self.info_set('current task', 'claim daily')
        self.openF2Book('gray_book_quest')
        if not self.find_one('boss_proceed', box=self.box_of_screen(0.803, 0.189, 0.960, 0.312)):
            self.log_info(self.tr('no_boss_proceed, click claim'))
            # Click [Guidebook] in [Terminal] interface
            self.click(0.885, 0.250, after_sleep=2)
        self.log_info(self.tr('claim daily reward via  coordinate'))
        self.click(0.930, 0.882, after_sleep=1)
        self.ensure_main(time_out=10)


from ok import run_task
from config import config

if __name__ == "__main__":
    run_task(config, task=DailyTask, debug=True)
