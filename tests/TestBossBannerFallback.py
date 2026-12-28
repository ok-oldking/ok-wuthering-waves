# -*- coding: utf-8 -*-
"""顶部 boss 名字条兜底（战斗判定辅助证据）回归测试。

现场：云游戏刷 4cost 时鼠标中键（锁敌）丢包一次 -> has_target 读不到锁定金圈，
红血条又被技能特效/串流压缩盖住 -> 连续几秒无敌人 -> 脱战站桩被打死。
兜底只做一件事：顶部名字条还在，就不许因为"这帧没读到血条"提前脱战。

两条边界都在这里钉住：
- 续命窗口必须跟着"这一轮遮挡"走，两次遮挡隔多久都各自重新计 20 秒；
- "亮"不等于"有字"，雪地/天空/大片亮斑不能把这条判据撑住。
"""
import time
import unittest
from unittest.mock import patch

import numpy as np

from src.combat.CombatCheck import BOSS_BANNER_MAX_HOLD, BOSS_BANNER_BOX, CombatCheck

W, H = 1920, 1080

# 名字条所在的像素区域（与生产同一套换算：比例 -> 1920x1080 屏幕）
STRIP_LEFT = int(BOSS_BANNER_BOX[0] * W)
STRIP_TOP = int(BOSS_BANNER_BOX[1] * H)
STRIP_RIGHT = int(BOSS_BANNER_BOX[2] * W)
STRIP_BOTTOM = int(BOSS_BANNER_BOX[3] * H)


class FrameCheck(CombatCheck):
    """把只读 property frame 换成普通类属性，测试里可直接塞合成帧。"""

    frame = None


class BannerBox:
    """按生产比例的 top-center 框裁图，检测阈值和真实条带同一尺度。"""

    def crop_frame(self, frame):
        return frame[STRIP_TOP:STRIP_BOTTOM, STRIP_LEFT:STRIP_RIGHT]


class FakeScene:

    def in_combat(self):
        return None

    def set_in_combat(self):
        return True

    def set_not_in_combat(self):
        return False


def scene(dark=(30, 35, 40)):
    return np.full((H, W, 3), dark, dtype=np.uint8)


def with_boss_name(frame, glyphs=4):
    """在名字条位置画几个"字"：每字三条浅色笔画，字间留缝 —— 笔画是碎的。"""
    glyph_w, stroke_h, gap, stroke_gap = 50, 6, 14, 5
    total = glyphs * glyph_w + (glyphs - 1) * gap
    x = STRIP_LEFT + (STRIP_RIGHT - STRIP_LEFT - total) // 2
    y = STRIP_TOP + 8
    for _ in range(glyphs):
        for stroke in range(3):
            top = y + stroke * (stroke_h + stroke_gap)
            frame[top:top + stroke_h, x:x + glyph_w] = 245
        x += glyph_w + gap
    return frame


def snowy_scene():
    """雪地：整条框都被刷亮。"""
    return np.full((H, W, 3), 242, dtype=np.uint8)


def bright_sky():
    """过曝天空：顶部亮、往下渐变，整条框依然是亮的。"""
    frame = np.zeros((H, W, 3), dtype=np.uint8)
    for y in range(H):
        frame[y, :, :] = min(255, 200 + y // 8)
    return frame


def sky_with_big_cloud():
    """明亮天空里飘一块大白云：面积够大，但只有一块，不是字。"""
    frame = bright_sky()
    frame[STRIP_TOP:STRIP_BOTTOM, STRIP_LEFT + 120:STRIP_LEFT + 320] = 250
    return frame


def sky_with_cloud_band():
    """横贯整条框的亮云带：占比直接超过上界。"""
    frame = scene((120, 150, 190))
    frame[STRIP_TOP + 5:STRIP_BOTTOM - 5, STRIP_LEFT:STRIP_RIGHT] = 235
    return frame


def snow_with_watermark():
    """雪地上一个很小的白色 UI 水印：面积占比低于下界。"""
    frame = scene((70, 75, 80))
    frame[STRIP_TOP + 20:STRIP_TOP + 26, STRIP_LEFT + 40:STRIP_LEFT + 60] = 240
    return frame


def make_check(browser=True, frame=None, enabled=True):
    check = FrameCheck.__new__(FrameCheck)
    check.frame = frame
    check.is_browser = lambda: browser
    check.box_of_screen = lambda *a, **k: BannerBox()
    check.boss_banner_enabled = lambda: enabled
    check._boss_banner_hit = False
    check._boss_banner_since = 0
    check._boss_banner_checked_at = 0
    return check


class BossBannerTextTest(unittest.TestCase):

    def test_dark_scene_has_no_text(self):
        check = make_check(frame=scene())
        self.assertAlmostEqual(check.boss_banner_text_ratio(), 0.0)
        self.assertFalse(check.boss_banner_is_text())

    def test_boss_name_counts_as_text(self):
        check = make_check(frame=with_boss_name(scene()))
        self.assertGreater(check.boss_banner_text_ratio(), 0.010)
        self.assertTrue(check.boss_banner_is_text())

    def test_no_frame_returns_none(self):
        check = make_check(frame=None)
        self.assertIsNone(check.boss_banner_text_ratio())
        self.assertFalse(check.boss_banner_is_text())

    def test_colorful_effects_are_not_text(self):
        # 饱和的彩色特效（技能光效）不算：名字条是浅色低饱和
        check = make_check(frame=scene(dark=(0, 120, 255)))
        self.assertAlmostEqual(check.boss_banner_text_ratio(), 0.0)
        self.assertFalse(check.boss_banner_is_text())

    def test_snow_is_not_text(self):
        # 雪地：占比远超上界，再亮也不是字
        check = make_check(frame=snowy_scene())
        self.assertFalse(check.boss_banner_is_text())

    def test_bright_sky_is_not_text(self):
        check = make_check(frame=bright_sky())
        self.assertFalse(check.boss_banner_is_text())

    def test_single_big_cloud_is_not_text(self):
        # 占比在区间内，但只有一整块大的：不是笔画，是云
        check = make_check(frame=sky_with_big_cloud())
        ratio, glyphs = check._boss_banner_metrics()
        self.assertLess(glyphs, 3)
        self.assertFalse(check.boss_banner_is_text())

    def test_cloud_band_is_not_text(self):
        check = make_check(frame=sky_with_cloud_band())
        self.assertFalse(check.boss_banner_is_text())

    def test_tiny_watermark_on_snow_is_not_text(self):
        check = make_check(frame=snow_with_watermark())
        self.assertFalse(check.boss_banner_is_text())


class BossBannerPresentTest(unittest.TestCase):

    def test_disabled_switch_returns_false(self):
        check = make_check(frame=with_boss_name(scene()), enabled=False)
        self.assertFalse(check.boss_banner_present())

    def test_non_browser_returns_false(self):
        check = make_check(browser=False, frame=with_boss_name(scene()))
        self.assertFalse(check.boss_banner_present())

    def test_banner_detected(self):
        check = make_check(frame=with_boss_name(scene()))
        self.assertTrue(check.boss_banner_present())

    def test_plain_scene_not_detected(self):
        check = make_check(frame=scene())
        self.assertFalse(check.boss_banner_present())

    def test_bright_scene_not_detected(self):
        check = make_check(frame=snowy_scene())
        self.assertFalse(check.boss_banner_present())

    def test_interval_caches_last_result(self):
        check = make_check(frame=with_boss_name(scene()))
        self.assertTrue(check.boss_banner_present())
        # 节流窗口内换成空场景，仍沿用上一次结果，不逐帧算掩膜
        check.frame = scene()
        self.assertTrue(check.boss_banner_present())

    def test_max_hold_gives_up(self):
        check = make_check(frame=with_boss_name(scene()))
        self.assertTrue(check.boss_banner_present())
        # 名字条一直挂着超过上限 -> 放行，避免常驻 UI 文字把战斗永远撑住
        check._boss_banner_since = time.time() - (BOSS_BANNER_MAX_HOLD + 5)
        check._boss_banner_checked_at = 0
        self.assertFalse(check.boss_banner_present())


class BossBannerHoldWindowTest(unittest.TestCase):
    """续命窗口只覆盖"这一轮遮挡"，不能把整场战斗的时间累加进去。"""

    def test_two_occlusions_far_apart_each_get_a_full_window(self):
        check = make_check(frame=with_boss_name(scene()))
        with patch.object(time, 'time') as clock:
            clock.return_value = 1000.0
            self.assertTrue(check.boss_banner_present())
            self.assertEqual(check._boss_banner_since, 1000.0)

            # 血条恢复 / 名字条消失：窗口清零，不能把起点留在第 10 秒
            check.frame = scene()
            check._boss_banner_checked_at = 0
            clock.return_value = 1010.0
            self.assertFalse(check.boss_banner_present())
            self.assertEqual(check._boss_banner_since, 0)

            # 第 60 秒又被盖住：这是新的一轮，必须重新兜底而不是立刻放弃
            check.frame = with_boss_name(scene())
            check._boss_banner_checked_at = 0
            clock.return_value = 1060.0
            self.assertTrue(check.boss_banner_present())
            self.assertEqual(check._boss_banner_since, 1060.0)

            # 这一轮撑到接近上限仍然成立
            check._boss_banner_checked_at = 0
            clock.return_value = 1060.0 + BOSS_BANNER_MAX_HOLD - 1
            self.assertTrue(check.boss_banner_present())

            # 超过上限才放手
            check._boss_banner_checked_at = 0
            clock.return_value = 1060.0 + BOSS_BANNER_MAX_HOLD + 1
            self.assertFalse(check.boss_banner_present())

    def test_health_bar_return_resets_the_hold(self):
        check = FrameCheck.__new__(FrameCheck)
        check._boss_banner_hit = True
        check._boss_banner_since = time.time() - (BOSS_BANNER_MAX_HOLD + 30)
        check.reset_boss_banner_hold()
        self.assertEqual(check._boss_banner_since, 0)
        self.assertFalse(check._boss_banner_hit)


class BossBannerCombatExitTest(unittest.TestCase):
    """兜底唯一的作用点：不该在名字条还挂着时提前脱战。"""

    def _prepare(self, banner_present):
        check = FrameCheck.__new__(FrameCheck)
        check.frame = with_boss_name(scene())
        check._in_liberation = False
        check._in_combat = True
        check.last_in_realm_not_combat = 0
        check.target_enemy_time_out = 3
        check.combat_end_condition = None
        check.scene = FakeScene()
        check.check_f_break = lambda: None
        check.get_current_char = lambda: None
        check.on_combat_check = lambda: True
        check.has_target = lambda *a, **k: False
        check.check_health_bar = lambda: False
        check.is_browser = lambda: True
        check.is_adb = lambda: False
        check.boss_banner_enabled = lambda: True
        check.boss_banner_present = lambda: banner_present
        check.box_of_screen = lambda *a, **k: BannerBox()
        check.cloud_health_bar_grace = lambda has_health, grace=3: bool(has_health)
        check.target_enemy = lambda *a, **k: False
        check.should_check_monthly_card = lambda: False
        check.log_info = lambda *a, **k: None
        check.log_debug = lambda *a, **k: None
        check.log_error = lambda *a, **k: None
        check.reset_calls = []
        check.reset_to_false = lambda reason='': check.reset_calls.append(reason) or False
        return check

    def test_banner_keeps_combat(self):
        check = self._prepare(banner_present=True)
        self.assertTrue(check.do_check_in_combat(None))
        self.assertEqual(check.reset_calls, [])

    def test_no_banner_exits_combat(self):
        check = self._prepare(banner_present=False)
        self.assertFalse(check.do_check_in_combat(None))
        self.assertEqual(check.reset_calls, ['target enemy failed'])

    def test_health_bar_still_wins(self):
        check = self._prepare(banner_present=False)
        check.check_health_bar = lambda: True
        self.assertTrue(check.do_check_in_combat(None))
        self.assertEqual(check.reset_calls, [])

    def test_health_bar_return_clears_the_hold(self):
        # 血条回来了说明这轮遮挡结束：起点归零，下一次遮挡重新计 20 秒
        check = self._prepare(banner_present=True)
        check._boss_banner_since = time.time() - (BOSS_BANNER_MAX_HOLD + 30)
        check._boss_banner_hit = True
        check.check_health_bar = lambda: True
        self.assertTrue(check.do_check_in_combat(None))
        self.assertEqual(check._boss_banner_since, 0)
        self.assertFalse(check._boss_banner_hit)


if __name__ == '__main__':
    unittest.main()
