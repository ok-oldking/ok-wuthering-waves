import re
import time

import cv2
import numpy as np

import sys
from copy import copy

from ok import find_boxes_by_name, Logger, calculate_color_percentage, TaskDisabledException
from ok import find_color_rectangles, get_mask_in_color_range, is_pure_black
from src import text_white_color
from src.Labels import Labels
from src.char.Roccia import Roccia
from src.task.BaseWWTask import BaseWWTask

logger = Logger.get_logger(__name__)
# 云游戏血条消失后仍视为战斗中的秒数, 之后才检查结束条件(声骸识别)
CLOUD_HEALTH_LOST_GRACE = 3
# 云游戏锁定图标: 锁定时骷髅外圈为金色, 未锁定为灰色。视频压缩后 has/no_target_cloud 模板分数只差约 0.01,
# 只用模板定位图标(位置随角色技能栏布局变化), 再看图标内金色像素占比判断是否锁定。
CLOUD_LOCK_SEARCH_BOX = (0.62, 0.85, 0.84, 0.95)
CLOUD_LOCK_GOLD_RATIO = 0.02
# 云游戏画面有串流延迟, 中键锁定后要等更久才能看到金圈, 点得太快会把刚锁定的目标又切掉
CLOUD_RETARGET_INTERVAL = 0.8
CLOUD_RETARGET_SETTLE = 0.4
# PC 重锁: 中键是锁定/解锁切换键。点完如果立刻用点击前的旧帧判定, 就会以为还没锁上
# 而再点一次, 而锁定状态下再按中键会解除锁定, 于是形成"锁上-解除"的高频振荡
# (日志里每 0.6s 一条 target lost)。所以点完先等锁定生效、刷新帧, 再判定。
RETARGET_SETTLE = 0.2
RETARGET_CLICK_INTERVAL = 0.45
# 串流血条的渐变/压缩会让同一条血条仅约 60% 像素落在颜色范围内。
CLOUD_HEALTH_BAR_FILL = 0.6
# ---- 顶部 boss 名字条兜底(辅助证据, 不是找怪的判据) ----
# 现场: 云游戏里中键锁敌丢包 -> 只锁上一次就以为锁上了, has_target 读不到锁定金圈,
# 红血条又被技能特效/串流压缩盖住 -> 连续几秒无敌人 -> 脱战站桩被打死。
# 这条兜底只看"顶部 boss 名字条还在不在": 有名字条 = 这一场没打完, 只用来阻止提前脱战,
# 不参与进战/找怪, 也不会让角色主动开打。
# 默认关闭: 「设置 → Cloud Game → Boss Banner Fallback」按需打开。
BOSS_BANNER_BOX = (1269 / 3840, 40 / 2160, 2533 / 3840, 152 / 2160)
# boss 名字是浅色低饱和文字; 阈值按占框像素比给, 纯场景/天空基本为 0。
# 换算下来约等于「框里出现 3 个汉字以上」的文字量, 低于它(单个水印之类)不算。
BOSS_BANNER_TEXT_RATIO = 0.010
# 上界: 雪地/天空/大面积白光会把整条框刷亮, 那不是字。超过这个比例直接否掉。
BOSS_BANNER_TEXT_RATIO_MAX = 0.35
# 字是碎的: 名字笔画在框里形成若干小连通块。整块亮面(云、雪、光斑)只有一两块,
# 而且单块就占掉框的很大一片, 所以只数"面积在 8 像素以上、但不超过框面积 2%"的块。
BOSS_BANNER_MIN_GLYPHS = 3
BOSS_BANNER_GLYPH_AREA = 8
BOSS_BANNER_GLYPH_MAX_SHARE = 0.02
# 检图节流: 只在临界点附近才会走到, 2 秒一次足够, 也避免逐帧算掩膜。
BOSS_BANNER_INTERVAL = 2.0
# 上限: 只有名字条一项证据时最多续命这么久, 之后照常脱战 —— 防止某个常驻 UI
# 文字把战斗判据永远撑住(表现为怪死了也不去拾取)。
BOSS_BANNER_MAX_HOLD = 20.0


class CombatCheck(BaseWWTask):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._in_combat = False
        self.skip_combat_check = False
        self.boss_lv_template = None
        self.boss_lv_mask = None
        self._in_liberation = False  # return True
        self.has_count_down = False
        self.sleep_check_interval = 0.4
        self.last_out_of_combat_time = 0
        self.boss_lv_box = None
        self.boss_health_box = None
        self.boss_health = None
        self.last_break_check_time = 0
        self.out_of_combat_reason = ""
        self.last_in_realm_not_combat = 0
        self._last_liberation = 0
        self.target_enemy_time_out = 3
        self.switch_char_time_out = 5
        self.combat_end_condition = None
        self.has_lavitator = False
        self.target_enemy_error_notified = False
        self._cloud_health_lost_at = 0
        self._boss_banner_hit = False
        self._boss_banner_since = 0
        self._boss_banner_checked_at = 0
        self.cds = {
        }
        self.esc_count = 0
        self.can_break = False

    @property
    def in_liberation(self):
        return self._in_liberation

    @in_liberation.setter
    def in_liberation(self, value):
        self._in_liberation = value
        if value:
            self._last_liberation = time.time()

    def on_combat_check(self):
        return True

    def reset_to_false(self, reason=""):
        self.out_of_combat_reason = reason
        self.do_reset_to_false()
        return False

    def do_reset_to_false(self):
        self.cds = {}
        self._in_combat = False
        self.skip_combat_check = False
        self.boss_lv_mask = None
        self.esc_count = 0
        self.boss_lv_template = None
        self.in_liberation = False  # return True
        self.has_count_down = False
        self.last_out_of_combat_time = 0
        self.boss_lv_box = None
        self.boss_health = None
        self.boss_health_box = None
        self._cloud_health_lost_at = 0
        self._boss_banner_hit = False
        self._boss_banner_since = 0
        self._boss_banner_checked_at = 0
        self.last_in_realm_not_combat = 0
        self.has_lavitator = False
        self.can_break = False
        self.scene.set_not_in_combat()
        return False

    def check_f_break(self):
        if self.can_break:
            return True
        if self.find_one(Labels.f_break_full, threshold=0.92):
            self.logger.debug('found f_break_full')
            self.can_break = True
            return True
        if not self.can_break and not self._in_liberation and time.time() - self.last_break_check_time > 1:
            self.last_break_check_time = time.time()
            if self.find_one('f_break', box=self.box_of_screen(0.2, 0.2, 0.75,
                                                               0.8, hcenter=True, vcenter=True), target_height=720):
                if not self.is_pick_f():
                    self.can_break = True
                    return True

    def f_break(self):
        if self.can_break or self.check_f_break():
            start = time.time()
            while time.time() - start < 0.5 or (time.time() - start < 5 and (self.can_break or self.check_f_break())):
                self.send_key('f', after_sleep=0.1)
                self.click(after_sleep=0.1)
                self.can_break = False
            return True

    def check_count_down(self):
        count_down_area = self.box_of_screen_scaled(3840, 2160, 1820, 266, 2100,
                                                    340, name="check_count_down", hcenter=True)
        count_down = self.calculate_color_percentage(text_white_color,
                                                     count_down_area)

        if self.has_count_down:
            if count_down < 0.03:
                numbers = self.ocr(box=count_down_area, match=count_down_re)
                if self.debug:
                    self.screenshot(f'count_down disappeared {count_down:.2f}%')
                logger.info(f'count_down disappeared {numbers} {count_down:.2f}%')
                if not numbers:
                    self.has_count_down = False
                    return False
                else:
                    return True
            else:
                return True
        else:
            if count_down > 0.03:
                numbers = self.ocr(box=count_down_area, match=count_down_re)
                if numbers:
                    self.has_count_down = True
                logger.info(f'set count_down to {self.has_count_down}  {numbers} {count_down:.2f}%')
            return self.has_count_down

    @property
    def target_area_box(self):
        return self.box_of_screen(0.1, 0.10, 0.9, 0.9, hcenter=True, name="target_area_box")

    def is_boss(self):
        return self.find_one('boss_break_shield') or self.find_one('boss_break_lock')

    def do_check_in_combat(self, target):
        if self.in_liberation:
            return True
        if self._in_combat:
            if self.scene.in_combat() is not None:
                return self.scene.in_combat()
            self.check_f_break()
            if current_char := self.get_current_char():
                if current_char.skip_combat_check():
                    return self.scene.set_in_combat()
            if not self.on_combat_check():
                self.log_info(self.tr('on_combat_check failed'))
                return self.reset_to_false(reason='on_combat_check failed')
            if self.has_target():
                self.last_in_realm_not_combat = 0
                return self.scene.set_in_combat()
            has_health = self.check_health_bar()
            if has_health:
                # 血条回来了: 这一轮遮挡结束, 兜底的续命窗口重新计时
                self.reset_boss_banner_hold()
            elif self.boss_banner_present():
                # 顶部名字条还挂着, 但红色血条这一帧没读到: 串流压缩把血条切成两段、
                # 大招特效盖住、或者中键丢包根本没锁上。按"还有敌人"处理, 别让
                # 几秒无敌人窗口把还在打的场判成脱战(角色站桩被打死)。
                has_health = True
            if self.is_browser() and self.cloud_health_bar_grace(has_health):
                # 云游戏: 未锁定但敌人血条仍在(或刚消失不久)即视为战斗中,
                # 且要先于结束条件判断, 避免技能特效/血条闪烁让声骸识别误判战斗结束
                self.last_in_realm_not_combat = 0
                return self.scene.set_in_combat()
            if self.combat_end_condition is not None and self.combat_end_condition():
                return self.reset_to_false(reason='end condition reached')
            retarget_timeout = 30 if has_health else self.target_enemy_time_out
            if self.target_enemy(wait=True, time_out=retarget_timeout, check_health=has_health):
                logger.debug(f'retarget enemy succeeded')
                return self.scene.set_in_combat()
            if self.should_check_monthly_card() and self.handle_monthly_card():
                return self.scene.set_in_combat()
            logger.info('target_enemy failed, try recheck break out of combat')
            return self.reset_to_false(reason='target enemy failed')
        else:
            from src.task.AutoCombatTask import AutoCombatTask
            chars_loaded = self.load_chars()
            has_target = self.has_target()
            if not has_target and target:
                self.log_debug('try target')
                self.middle_click(after_sleep=0.1)
            in_combat = has_target or ((self.config.get('Auto Target') or not isinstance(self,
                                                                                         AutoCombatTask)) and self.check_health_bar())
            if in_combat:
                if not has_target and not self.target_enemy(wait=True):
                    if not self.target_enemy_error_notified:
                        self.target_enemy_error_notified = True
                        self.log_error(self.tr('Target enemy failed, please disable Nvidia/AMD Filter or Sharpening!'),
                                       notify=True)
                    return False
                self.has_lavitator = self.find_one('edge_levitator', threshold=0.65)
                self.log_info(self.tr('enter combat {has_lavitator}').format(has_lavitator=self.has_lavitator))
                self._in_combat = chars_loaded or self.load_chars()
                return self._in_combat

    def in_combat(self, target=False):
        self.in_sleep_check = True
        try:
            return self.do_check_in_combat(target)
        except TaskDisabledException:
            raise
        except Exception as e:
            logger.error(f'do_check_in_combat:', e)
        finally:
            self.in_sleep_check = False

    def ensure_levitator(self):  # 目前未使用
        if not self.config.get('Check Levitator', True):
            return True
        if levi := self.find_one('edge_levitator', threshold=0.6):
            self.log_debug('edge levitator found {}'.format(levi))
            return True
        if self.has_char(Roccia):
            if self.find_one('levitator_roccia', threshold=0.6):
                return True
        if self.is_open_world_auto_combat():
            return False
        start = time.time()
        self.sleep(0.2)
        if levi := self.find_one('edge_levitator', threshold=0.6):
            self.log_debug('recheck edge levitator found {}'.format(levi))
            return True
        while time.time() - start < 1 and self.in_team()[0]:
            self.send_key_down(self.key_config.get('Wheel Key'))
            self.sleep(0.4)
        if self.in_team()[0]:
            self.log_info(self.tr('can not open wheel'))
            self.send_key_up(self.key_config.get('Wheel Key'))
            self.sleep(0.1)
            return False
        levitator = self.wait_feature('wheel_levitator', threshold=0.65, box=self.box_of_screen(0.27, 0.16, 0.68, 0.76))
        self.sleep(0.1)
        if not levitator:
            self.send_key_up(self.key_config.get('Wheel Key'))
            raise Exception('no levitator tool in the tab wheel!')
        # With the ChildSession interaction the game runs in a separate session: move()
        # already places that session's cursor, and the host cursor must stay untouched.
        on_host = sys.platform == 'win32' and type(self.executor.interaction).__name__ != 'ChildSessionInteraction'
        if on_host:
            import win32api
        old = win32api.GetCursorPos() if on_host else None
        self.move(levitator.x, levitator.y)
        if on_host:
            abs_pos = self.executor.interaction.capture.get_abs_cords(levitator.x, levitator.y)
            win32api.SetCursorPos(abs_pos)
        self.sleep(0.1)
        self.send_key_up(self.key_config.get('Wheel Key'))
        self.sleep(0.2)
        if on_host:
            win32api.SetCursorPos(old)
        if not self.wait_feature('edge_levitator', threshold=0.6, time_out=1):
            if self.has_char(Roccia):
                if self.find_one('levitator_roccia', threshold=0.6):
                    return True
        self.log_debug(f'ensuring leviator succees {levitator}')
        return self.target_enemy()

    def log_time(self, start, name):
        logger.debug(f'check cost {name} {time.time() - start}')
        return True

    def ocr_lv_text(self):
        lvs = self.ocr(box=self.target_area_box,
                       match=re.compile(r'lv\.\d{1,3}', re.IGNORECASE),
                       target_height=540, name='lv_text')
        return lvs

    def get_target_names(self):
        has_name = 'has_target'
        no_name = 'no_target'
        if self.is_browser():
            has_name += '_cloud'
            no_name += '_cloud'
        elif self.width == 1600:
            has_name += '_169'
            no_name += '_169'
        return has_name, no_name

    def allow_target_box_short_combat_check(self):
        if hasattr(self, 'get_current_char') and (current_char := self.get_current_char(raise_exception=False)):
            return getattr(current_char, 'target_box_short_combat_check', False)
        return False

    def _target_region(self, name):
        box = self.get_box_by_name(name)
        # The Mac HUD puts the lock glyph up to 16 px farther right.
        if self.mac_foreground and (self.width, self.height) == (1920, 1080):
            box = copy(box)
            box.width += 22
        return box

    def has_target(self, double_check=False):
        if self.is_browser():
            return self.cloud_has_target()
        threshold = 0.6
        has_name, no_name = self.get_target_names()
        best = self.find_best_match_in_box(self._target_region(has_name).scale(1.1), [has_name, no_name],
                                           threshold=threshold)
        if not best:
            best = self.find_best_match_in_box(self._target_region('box_target_enemy_long'),
                                               [has_name, no_name],
                                               threshold=threshold)
        if not best:
            best = self.find_best_match_in_box(self._target_region('target_box_long2'), [has_name, no_name],
                                               threshold=threshold)
        if not best and self.allow_target_box_short_combat_check() and self.find_best_match_in_box(
                self._target_region('target_box_short'), [has_name, no_name], threshold=threshold):
            return True

        if not best:
            best = self.find_best_match_in_box(self._target_region(has_name).scale(1.1, 2.0),
                                               [has_name, no_name],
                                               threshold=threshold)
            if best and self.esc_count == 0:
                if double_check:
                    logger.error(f'try fix bear echo')
                    self.send_key('esc', after_sleep=2)
                    self.send_key('esc', after_sleep=1.5)
                    self.esc_count = 1
                    return False
                else:
                    self.sleep(1)
                    return self.has_target(double_check=True)
        return best and best.name == has_name

    def cloud_health_bar_grace(self, has_health, grace=CLOUD_HEALTH_LOST_GRACE):
        """云游戏: 血条可见, 或消失未超过 grace 秒(低血量/特效/压缩导致的闪烁), 返回 True。"""
        now = time.time()
        if has_health:
            self._cloud_health_lost_at = 0
            return True
        if not self._cloud_health_lost_at:
            self._cloud_health_lost_at = now
        return now - self._cloud_health_lost_at < grace

    def cloud_lock_icon_gold_ratio(self):
        """云游戏: 定位锁定图标, 返回其中金色像素占比; 找不到图标返回 None。"""
        icon = self.find_best_match_in_box(self.box_of_screen(*CLOUD_LOCK_SEARCH_BOX), list(self.get_target_names()),
                                           threshold=0.6)
        if not icon or self.frame is None:
            return None
        crop = self.frame[icon.y:icon.y + icon.height, icon.x:icon.x + icon.width]
        if crop.size == 0:
            return None
        gold = cv2.inRange(cv2.cvtColor(crop, cv2.COLOR_BGR2HSV), (15, 90, 150), (35, 255, 255))
        return np.count_nonzero(gold) / gold.size

    def cloud_has_target(self):
        """云游戏: 锁定图标外圈为金色即已锁定。"""
        ratio = self.cloud_lock_icon_gold_ratio()
        return ratio is not None and ratio >= CLOUD_LOCK_GOLD_RATIO

    def target_visible(self):
        """PC 看锁定图标; 云游戏锁定图标或敌人血条(如 boss 入场后出现)任一可见即可。"""
        if self.is_browser():
            return self.has_target() or self.check_health_bar()
        return self.has_target()

    def target_enemy(self, wait=True, time_out=None, check_health=False):
        if not wait:
            self.middle_click()
            return
        if self.target_visible():
            return True
        timeout = self.target_enemy_time_out if time_out is None else time_out
        logger.info(f'target lost try retarget {timeout}')
        start = time.time()
        health_lost_start = None
        is_browser = self.is_browser()
        if is_browser:
            interval, settle = CLOUD_RETARGET_INTERVAL, CLOUD_RETARGET_SETTLE
        else:
            interval, settle = RETARGET_CLICK_INTERVAL, RETARGET_SETTLE
        while time.time() - start < timeout:
            # 点锁定键 -> 等游戏应用锁定 -> 刷新帧 -> 再判定。
            # 不能用点击前的旧帧判定后马上补点: 已锁定时再按中键会解除锁定。
            # 使用 BaseTask.sleep 避免经由 BaseWWTask.sleep -> check_for_monthly_card 重入 in_combat。
            if self.middle_click(interval=interval):
                remaining = timeout - (time.time() - start)
                if remaining > 0:
                    super(BaseWWTask, self).sleep(min(settle, remaining))
            self.next_frame()
            if self.target_visible():
                return True
            if check_health:
                # 云游戏分支的 target_visible() 已在当前帧检查过 check_health_bar()，避免重复识图
                if is_browser or not self.check_health_bar():
                    if health_lost_start is None:
                        health_lost_start = time.time()
                    elif time.time() - health_lost_start > 1.2:
                        logger.info('health bar disappeared during retarget')
                        return False
                else:
                    health_lost_start = None
        return False

    def _boss_banner_metrics(self):
        """顶部名字条的 (浅色像素占比, 像字的连通块数); 读不到帧返回 None。

        只算"这条框里有没有字", 不做语义 OCR: 云串流压缩下名字笔画会糊,
        逐帧 OCR 又贵又不稳。但只按颜色占比会被明亮场景骗过 —— 雪地、天空、
        大片白光都能把整条框刷成浅色低饱和 —— 所以还要求它是"碎的":
        名字笔画会留下若干小连通块, 而云/雪/光斑只有一两块且单块很大。
        """
        frame = getattr(self, 'frame', None)
        if frame is None or getattr(frame, 'size', 0) == 0:
            return None
        box = self.box_of_screen(*BOSS_BANNER_BOX, hcenter=True, vcenter=True)
        crop = box.crop_frame(frame)
        if crop is None or getattr(crop, 'size', 0) == 0 or getattr(crop, 'ndim', 0) != 3:
            return None
        if crop.shape[1] > 960:
            scale = 960 / crop.shape[1]
            crop = cv2.resize(crop, (960, max(1, int(crop.shape[0] * scale))))
        pixels = crop.astype(np.int16)
        max_channel = pixels.max(axis=2)
        min_channel = pixels.min(axis=2)
        mask = ((max_channel >= 185) & ((max_channel - min_channel) <= 45)).astype(np.uint8)
        ratio = float(np.count_nonzero(mask)) / mask.size
        if ratio < BOSS_BANNER_TEXT_RATIO or ratio > BOSS_BANNER_TEXT_RATIO_MAX:
            # 太少 = 没字; 太多 = 整条框被场景刷亮, 不用再数连通块
            return ratio, 0
        max_area = max(BOSS_BANNER_GLYPH_AREA, int(mask.size * BOSS_BANNER_GLYPH_MAX_SHARE))
        count, _, stats, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
        glyphs = sum(1 for i in range(1, count)
                     if BOSS_BANNER_GLYPH_AREA <= stats[i, cv2.CC_STAT_AREA] <= max_area)
        return ratio, glyphs

    def boss_banner_text_ratio(self):
        """顶部名字条里浅色像素占框的比例; 读不到帧返回 None（仅用于日志与测试）。"""
        metrics = self._boss_banner_metrics()
        return None if metrics is None else metrics[0]

    def boss_banner_is_text(self, metrics=None):
        """这条框里像不像"名字条文字": 浅色占比在区间内, 且碎成至少三块。

        明亮场景（雪地/天空/光斑）要么把整条框刷亮（占比超上界）, 要么只是一
        两块大面积亮斑（连通块太少/太大）, 都过不了这一关。
        """
        if metrics is None:
            metrics = self._boss_banner_metrics()
        if metrics is None:
            return False
        ratio, glyphs = metrics
        return ratio >= BOSS_BANNER_TEXT_RATIO and glyphs >= BOSS_BANNER_MIN_GLYPHS

    def boss_banner_enabled(self):
        """「Cloud Game → Boss Banner Fallback」开关; 读不到一律按关闭处理。

        默认关闭: 这条判据只当辅助, 想用的人自己打开; 关着时完全退回旧判据。
        """
        try:
            from ok import og
            executor = getattr(og, 'executor', None)
            global_config = getattr(executor, 'global_config', None) if executor is not None else None
            if global_config is None:
                return False
            cloud = global_config.get_config('Cloud Game') or {}
            if isinstance(cloud, dict):
                return bool(cloud.get('Boss Banner Fallback', False))
        except Exception as exc:
            logger.debug(f'boss banner config read failed: {exc}')
        return False

    def reset_boss_banner_hold(self):
        """兜底的续命窗口重新计时（名字条消失、或血条已经回来时调用）。

        只在第一次遮挡时记起点是不够的: 第 10 秒血条被盖一次、第 60 秒又被盖,
        起点还是第 10 秒, `now - since` 一算 50 秒就直接放弃了。所以窗口必须
        跟着"这一轮遮挡"走: 名字条一消失 / 血条一恢复, 计时归零。
        """
        self._boss_banner_since = 0
        self._boss_banner_hit = False

    def boss_banner_present(self):
        """顶部 boss 名字条还在 -> 这一场没打完。

        只作辅助证据: 不参与找怪、不会让角色主动开打, 只用来阻止"中键丢包 +
        血条被盖住"导致的提前脱战。带节流和最长续命时间, 防止某个常驻 UI
        文字把战斗判据永远撑住。默认关闭, 由「Boss Banner Fallback」开关控制。
        """
        if not self.boss_banner_enabled():
            return False
        if not self.is_browser():
            return False
        now = time.time()
        if now - getattr(self, '_boss_banner_checked_at', 0.0) < BOSS_BANNER_INTERVAL:
            return getattr(self, '_boss_banner_hit', False)
        self._boss_banner_checked_at = now
        metrics = self._boss_banner_metrics()
        hit = self.boss_banner_is_text(metrics)
        if hit:
            since = getattr(self, '_boss_banner_since', 0.0) or now
            self._boss_banner_since = since
            if now - since > BOSS_BANNER_MAX_HOLD:
                logger.info(f'boss banner held too long ({now - since:.1f}s), give up')
                hit = False
        else:
            # 名字条不见了: 这一段遮挡结束, 下一次遮挡重新计 20 秒
            self._boss_banner_since = 0
        if hit != getattr(self, '_boss_banner_hit', False):
            ratio = None if metrics is None else metrics[0]
            logger.info(f'boss banner {"found" if hit else "gone"} ratio={ratio}')
        self._boss_banner_hit = hit
        return hit

    def has_health_bar(self):
        if self._in_combat:
            min_height = self.height_of_screen(9 / 2160)
            max_height = min_height * 3
            min_width = self.width_of_screen(12 / 3840)
        else:
            min_height = self.height_of_screen(9 / 2160)
            max_height = min_height * 3
            min_width = self.width_of_screen(100 / 3840)

        browser = self.is_browser()
        boxes = find_color_rectangles(self.frame, enemy_health_color_red, min_width, min_height,
                                       max_height=max_height, threshold=CLOUD_HEALTH_BAR_FILL if browser else 0.95)
        if browser:
            # 放宽颜色填充后仍要求横向条形, 排除伤害数字和零散红色特效。
            boxes = [box for box in boxes if box.width >= box.height * 3]

        if len(boxes) > 0:
            self.draw_boxes('enemy_health_bar_red', boxes, color='blue')
            return True
        else:
            # 云游戏视频压缩会让少量血条像素偏离颜色范围, 放宽填充比例
            boxes = find_color_rectangles(self.frame, boss_health_color, min_width, min_height * 1.3,
                                          box=self.box_of_screen(1269 / 3840, 58 / 2160, 2533 / 3840, 200 / 2160,
                                                                 hcenter=True, vcenter=True),
                                          threshold=0.85 if self.is_browser() else 0.95)
            if len(boxes) == 1:
                self.boss_health_box = boxes[0]
                self.boss_health_box.width = 10
                self.boss_health_box.x += 6
                self.boss_health = self.boss_health_box.crop_frame(self.frame)
                self.draw_boxes('boss_health', boxes, color='blue')
                return True
        return False

    def check_health_bar(self):
        return self.has_health_bar() or self.is_boss()

    def keep_boss_text_white(self):
        cropped = self.boss_lv_box.crop_frame(self.frame)
        mask, area = get_mask_in_color_range(cropped, boss_white_text_color)
        if area / mask.shape[0] * mask.shape[1] < 0.05:
            mask, area = get_mask_in_color_range(cropped, boss_orange_text_color)
            if area / mask.shape[0] * mask.shape[1] < 0.05:
                mask, area = get_mask_in_color_range(cropped,
                                                     boss_red_text_color)
                if area / mask.shape[0] * mask.shape[1] < 0.05:
                    logger.error(f'keep_boss_text_white cant find text with the correct color')
                    return None, 0
        return cropped, mask


count_down_re = re.compile(r'\d\d')


def keep_only_white(frame):
    frame[frame != 255] = 0
    return frame


target_enemy_color_yellow = {
    'r': (0x84, 0xAD),  # Red range
    'g': (0x84, 0xAF),  # Green range
    'b': (0x20, 0x6F)  # Blue range
}  # 207,75,60

enemy_health_color_red = {
    'r': (174, 225),  # Red range
    'g': (55, 85),  # Green range
    'b': (55, 76)  # Blue range
}  # 207,75,60

enemy_health_color_black = {
    'r': (10, 55),  # Red range
    'g': (28, 50),  # Green range
    'b': (18, 70)  # Blue range
}

boss_white_text_color = {
    'r': (200, 255),  # Red range
    'g': (200, 255),  # Green range
    'b': (200, 255)  # Blue range
}

boss_orange_text_color = {
    'r': (218, 218),  # Red range
    'g': (178, 178),  # Green range
    'b': (68, 68)  # Blue range
}

boss_red_text_color = {
    'r': (200, 230),  # Red range
    'g': (70, 90),  # Green range
    'b': (60, 80)  # Blue range
}

boss_health_color = {
    'r': (245, 255),  # Red range
    'g': (30, 185),  # Green range
    'b': (4, 75)  # Blue range
}

aim_color = {
    'r': (150, 213),  # Red range
    'g': (148, 185),  # Green range
    'b': (22, 62)  # Blue range
}
