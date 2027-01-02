import time
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

import cv2
import numpy as np

from config import config
from ok.test.TaskTestCase import TaskTestCase
from src.char.BaseChar import BaseChar
from src.Labels import Labels
from src.char.CharFactory import get_char_by_pos
from src.task.AutoCombatTask import AutoCombatTask

config['debug'] = True


def return_true():
    return True


class TestBossBarAnchor(unittest.TestCase):
    def test_boss_bar_anchor_follows_current_window(self):
        task = MagicMock()
        task._in_combat = False
        task.height_of_screen.return_value = 9
        task.width_of_screen.return_value = 100
        with patch('src.combat.CombatCheck.find_color_rectangles', return_value=[]) as find:
            for width, height, browser, centered in [
                (3420, 2146, False, False), (3840, 2160, False, True),
                (2560, 1600, False, False), (3440, 1440, False, True),
                (2560, 1600, True, True),
            ]:
                with self.subTest(width=width, height=height, browser=browser):
                    task.width, task.height = width, height
                    task.is_browser.return_value = browser
                    self.assertFalse(AutoCombatTask.has_health_bar(task))
                    task.box_of_screen.assert_called_with(
                        1269 / 3840, 58 / 2160, 2533 / 3840, 200 / 2160,
                        hcenter=True, vcenter=centered)
                    self.assertEqual(find.call_args.kwargs['threshold'], 0.85 if browser else 0.75)


class TestCombatCheck(TaskTestCase):
    task_class = AutoCombatTask
    config = config

    def test_boss_bar_without_break_icons(self):
        # 只保留原图的血条，去掉破盾和锁定图标，避免图标识别掩盖血条漏检。
        image = Path(__file__).parent / 'images' / 'angle_130.png'
        source = cv2.imdecode(np.fromfile(image, dtype=np.uint8), cv2.IMREAD_COLOR)
        self.assertIsNotNone(source)
        bar = source[116:135, 1351:2491]
        with TemporaryDirectory() as directory:
            path = str(Path(directory) / 'boss_bar.png')
            # 16:10 比 4K 多 240 行。实际血条仍在 y=116，居中换算会向下偏移 120 行。
            for height, y, expected in [(2160, 116, True), (2400, 116, True), (2400, 236, False)]:
                with self.subTest(height=height, y=y):
                    frame = np.zeros((height, 3840, 3), dtype=np.uint8)
                    frame[y:y + bar.shape[0], 1351:2491] = bar
                    success, png = cv2.imencode('.png', frame)
                    self.assertTrue(success)
                    png.tofile(path)
                    self.set_image(path)
                    self.task.do_reset_to_false()
                    self.assertTrue(self.task.feature_exists('boss_break_shield'))
                    self.assertTrue(self.task.feature_exists('boss_break_lock'))
                    self.assertFalse(self.task.is_boss())
                    self.assertEqual(bool(self.task.check_health_bar()), expected)
                    if expected:
                        self.assertIsNotNone(self.task.boss_health_box)
                        self.assertEqual(self.task.boss_health_box.y, y)

    def test_boss_bar_with_antialiased_edges(self):
        # 斜角和抗锯齿边缘让整条填充率低于 95%, 满血和残血都不能漏检。
        for name in ('douling_gua_gzzz_1080p.png', 'douling_gua_g.png'):
            with self.subTest(name=name):
                self.task.do_reset_to_false()
                self.set_image(f'tests/images/{name}')
                self.assertTrue(self.task.has_health_bar())
                self.assertIsNotNone(self.task.boss_health_box)

    def test_loose_boss_color_is_not_a_bar(self):
        # 填充率过得了初筛, 但内部有空洞: 是特效而不是血条。
        frame = np.zeros((1440, 2560, 3), dtype=np.uint8)
        frame[75:88, 908:1667] = (40, 120, 255)
        frame[78:85, 908:1667:6] = 0
        self.task.do_reset_to_false()
        with TemporaryDirectory() as directory:
            path = str(Path(directory) / 'effect.png')
            cv2.imencode('.png', frame)[1].tofile(path)
            self.set_image(path)
            self.assertFalse(self.task.has_health_bar())

    def test_in_combat_check(self):
        self.task.ensure_levitator = return_true
        self.task.do_reset_to_false()
        self.set_image('tests/images/in_combat.png')
        in_combat = self.task.in_combat()
        # self.task.screenshot('in_combat.png', show_box=True)
        # time.sleep(1)
        self.assertTrue(in_combat)

    def test_4k_combat_check(self):
        self.task.ensure_levitator = return_true
        self.task.do_reset_to_false()
        self.set_image("ok_templates/57d8d801-BitBlt_True_3840x2160_1759986393607.1733_original.png")
        in_combat = self.task.in_combat()
        # self.task.screenshot('in_combat4k.png', show_box=True)
        # time.sleep(1)
        self.assertTrue(in_combat)

    def test_not_in_combat_check(self):
        self.task.ensure_levitator = return_true
        self.task.do_reset_to_false()
        self.set_image('tests/images/in_combat3.png')
        in_combat = self.task.in_combat()
        self.assertFalse(in_combat)

    def test_target_box_short(self):
        self.set_image('ok_templates/25.png')
        self.task.chars = [BaseChar(self.task, 0)]
        self.task.chars[0].is_current_char = True
        self.assertFalse(self.task.has_target())

        self.task.chars[0].target_box_short_combat_check = True
        self.assertTrue(self.task.has_target())
        self.assertTrue(BaseChar(self.task, 0).has_short_action())

    def test_lucilla_enables_target_box_short_combat_check_from_char_factory(self):
        class Box:
            def __init__(self, name):
                self.name = name

        class Match:
            def __init__(self, name):
                self.name = name
                self.confidence = 0.95

        class Task:
            char_config = {}

            def find_one(self, name, box=None, threshold=0.6):
                return Match(name) if name == Labels.char_lucilla else None

            def find_best_match_in_box(self, box, names, threshold=0.6):
                return Match(Labels.char_lucilla)

            def log_info(self, *args, **kwargs):
                pass

        lucilla = get_char_by_pos(Task(), Box('box_char_1'), 0, None)

        self.assertTrue(lucilla.target_box_short_combat_check)

    def test_enter_combat_loads_chars_before_target_check(self):
        task = AutoCombatTask.__new__(AutoCombatTask)
        task._abyss_force_combat_until = 0
        task._in_combat = False
        task.in_liberation = False
        task.chars = [None, None, None]
        task.config = {'Auto Target': True}
        task.target_enemy_error_notified = False
        task.find_one = lambda *args, **kwargs: False
        task.log_info = lambda *args, **kwargs: None
        task.is_browser = lambda: False
        order = []

        class Char:
            is_current_char = True

        def load_chars():
            order.append('load_chars')
            task.chars = [Char()]
            return True

        def has_target():
            order.append(('has_target', task.get_current_char() is not None))
            return True

        task.load_chars = load_chars
        task.has_target = has_target

        self.assertTrue(task.do_check_in_combat(False))
        self.assertEqual(order, ['load_chars', ('has_target', True)])

    def test_in_combat_retarget_with_health_bar_extends_timeout(self):
        task = AutoCombatTask.__new__(AutoCombatTask)
        task._abyss_force_combat_until = 0
        task._in_combat = True
        task.in_liberation = False
        task.scene = type('Scene', (), {'in_combat': lambda *args, **kwargs: None, 'set_in_combat': lambda *args, **kwargs: True})()
        task.check_f_break = lambda: None
        task.get_current_char = lambda: None
        task.on_combat_check = lambda: True
        task.has_target = lambda: False
        task.combat_end_condition = None
        task.check_health_bar = lambda: True
        task.target_enemy_time_out = 3
        task.is_browser = lambda: False

        calls = []
        task.target_enemy = lambda wait, time_out, check_health: calls.append((wait, time_out, check_health)) or True

        result = task.do_check_in_combat(False)
        self.assertTrue(result)
        self.assertEqual(calls, [(True, 30, True)])

    def test_in_combat_retarget_without_health_bar_uses_default_timeout(self):
        task = AutoCombatTask.__new__(AutoCombatTask)
        task._abyss_force_combat_until = 0
        task._in_combat = True
        task.in_liberation = False
        task.scene = type('Scene', (), {'in_combat': lambda *args, **kwargs: None, 'set_in_combat': lambda *args, **kwargs: True})()
        task.check_f_break = lambda: None
        task.get_current_char = lambda: None
        task.on_combat_check = lambda: True
        task.has_target = lambda: False
        task.combat_end_condition = None
        task.check_health_bar = lambda: False
        task.target_enemy_time_out = 3
        task.is_browser = lambda: False
        task.should_check_monthly_card = lambda: False
        task.reset_to_false = lambda reason: False

        calls = []
        task.target_enemy = lambda wait, time_out, check_health: calls.append((wait, time_out, check_health)) or False

        result = task.do_check_in_combat(False)
        self.assertFalse(result)
        self.assertEqual(calls, [(True, 3, False)])

    def test_target_enemy_breaks_early_when_health_bar_disappears(self):
        task = AutoCombatTask.__new__(AutoCombatTask)
        task.has_target = lambda: False
        task.middle_click = lambda **kwargs: None
        task.next_frame = lambda: None
        task.combat_end_condition = None
        task.target_enemy_time_out = 30
        task.check_health_bar = lambda: False
        task.is_browser = lambda: False

        start = time.time()
        result = task.target_enemy(wait=True, time_out=30, check_health=True)
        elapsed = time.time() - start

        self.assertFalse(result)
        self.assertLess(elapsed, 3.0)

    def _browser_in_combat_task(self, has_health):
        task = AutoCombatTask.__new__(AutoCombatTask)
        task._abyss_force_combat_until = 0
        task._in_combat = True
        task.in_liberation = False
        task.scene = type('Scene', (), {'in_combat': lambda *args, **kwargs: None,
                                        'set_in_combat': lambda *args, **kwargs: True})()
        task.check_f_break = lambda: None
        task.get_current_char = lambda: None
        task.on_combat_check = lambda: True
        task.has_target = lambda: False
        task.check_health_bar = lambda: has_health
        task.target_enemy_time_out = 3
        task.is_browser = lambda: True
        task._cloud_health_lost_at = 0
        return task

    def test_browser_health_bar_keeps_combat_without_retarget_or_end_check(self):
        task = self._browser_in_combat_task(has_health=True)
        task.combat_end_condition = lambda: self.fail('end condition must not run while the boss bar is visible')
        task.target_enemy = lambda **kwargs: self.fail('cloud cannot lock targets; do not retarget')

        self.assertTrue(task.do_check_in_combat(False))

    def test_browser_brief_health_bar_loss_stays_in_combat(self):
        task = self._browser_in_combat_task(has_health=False)
        task.combat_end_condition = lambda: self.fail('end condition must wait for the grace period')

        self.assertTrue(task.do_check_in_combat(False))
        self.assertTrue(task.do_check_in_combat(False))

    def test_browser_without_health_bar_checks_end_condition(self):
        task = self._browser_in_combat_task(has_health=False)
        task._cloud_health_lost_at = time.time() - 10
        task.combat_end_condition = lambda: True
        task.reset_to_false = lambda reason='': reason

        self.assertEqual(task.do_check_in_combat(False), 'end condition reached')

    def test_browser_target_enemy_accepts_health_bar_appearing(self):
        task = AutoCombatTask.__new__(AutoCombatTask)
        task.has_target = lambda: False
        task.middle_click = lambda **kwargs: None
        task.next_frame = lambda: None
        task.is_browser = lambda: True
        frames = iter([False, True])
        task.check_health_bar = lambda: next(frames, True)

        self.assertTrue(task.target_enemy(wait=True, time_out=3))

    def test_browser_target_visible_uses_lock_or_health_bar(self):
        task = AutoCombatTask.__new__(AutoCombatTask)
        task.is_browser = lambda: True
        task.has_target = lambda: True
        task.check_health_bar = lambda: self.fail('locked target needs no health bar check')
        self.assertTrue(task.target_visible())
        task.has_target = lambda: False
        task.check_health_bar = lambda: False
        self.assertFalse(task.target_visible())
        task.check_health_bar = lambda: True
        self.assertTrue(task.target_visible())

    def test_browser_retarget_waits_for_stream_before_clicking_again(self):
        task = AutoCombatTask.__new__(AutoCombatTask)
        task.is_browser = lambda: True
        task.has_target = lambda: False
        task.check_health_bar = lambda: False
        task.next_frame = lambda: None
        intervals = []
        task.middle_click = lambda interval=-1, **kwargs: intervals.append(interval)
        self.assertFalse(task.target_enemy(wait=True, time_out=0.05))
        self.assertTrue(intervals)
        self.assertTrue(all(i >= 0.8 for i in intervals))

    def test_browser_locked_target_keeps_combat(self):
        task = self._browser_in_combat_task(has_health=False)
        task.has_target = lambda: True
        task.combat_end_condition = lambda: self.fail('locked target must not check the end condition')
        self.assertTrue(task.do_check_in_combat(False))

    def test_pc_target_visible_uses_lock_icon(self):
        task = AutoCombatTask.__new__(AutoCombatTask)
        task.is_browser = lambda: False
        task.has_target = lambda: True
        task.check_health_bar = lambda: self.fail('PC uses the lock icon')
        self.assertTrue(task.target_visible())


class TestRetargetFrameOrder(unittest.TestCase):
    """重锁：必须先点击、等锁定生效、刷新帧，再判定，且不能经由月卡检查重入 in_combat。"""

    def _task(self, targets, click_result=True):
        task = AutoCombatTask.__new__(AutoCombatTask)
        task.is_browser = lambda: False
        task.check_health_bar = lambda: False
        remaining = list(targets)
        task.has_target = lambda: remaining.pop(0) if remaining else False
        order = []

        def middle_click(interval=-1, **kwargs):
            order.append(('click', interval))
            return click_result

        ex = MagicMock()
        ex.sleep = lambda seconds: order.append(('sleep', seconds))
        task._executor = ex
        task.middle_click = middle_click
        task.next_frame = lambda: order.append('next_frame')
        return task, order

    def test_judges_on_a_fresh_frame_after_the_click(self):
        task, order = self._task([False, True])

        self.assertTrue(task.target_enemy(wait=True, time_out=1))
        self.assertEqual(order, [('click', 0.45), ('sleep', 0.2), 'next_frame'])

    def test_skips_the_settle_when_the_click_is_throttled(self):
        task, order = self._task([False, True], click_result=False)

        self.assertTrue(task.target_enemy(wait=True, time_out=1))
        self.assertEqual(order, [('click', 0.45), 'next_frame'])

    def test_browser_keeps_the_stream_interval_with_shorter_settle(self):
        task, order = self._task([False, True])
        task.is_browser = lambda: True

        self.assertTrue(task.target_enemy(wait=True, time_out=1))
        self.assertEqual(order, [('click', 0.8), ('sleep', 0.4), 'next_frame'])

    def test_retarget_does_not_recurse_during_monthly_card_window(self):
        from src.scene.WWScene import WWScene

        task = AutoCombatTask.__new__(AutoCombatTask)
        task._in_combat = True
        task._abyss_force_combat_until = 0
        task.in_liberation = False
        task.in_sleep_check = False
        task.target_enemy_time_out = 3
        task.combat_end_condition = None
        task.scene = WWScene()
        task.last_click_time = 0
        ex = MagicMock()
        ex.reset_scene = lambda check_enabled=True: task.scene.reset()
        ex.sleep = lambda t: None
        ex.interaction = MagicMock()
        task._executor = ex
        task.width_of_screen = lambda x: int(1920 * x)
        task.height_of_screen = lambda y: int(1080 * y)
        task.is_browser = lambda: False
        task.check_f_break = lambda: None
        task.get_current_char = lambda: None
        task.on_combat_check = lambda: True
        task.has_target = lambda: False
        task.check_health_bar = lambda: False
        task.in_team_and_world = lambda: False
        task.handle_monthly_card = MagicMock(return_value=True)
        task.reset_to_false = lambda reason='': False

        now = [1000.0]
        task.next_monthly_card_start = 990.0
        depth = [0]
        max_depth = [0]
        orig_target_enemy = task.target_enemy

        def wrapped_target_enemy(*args, **kwargs):
            depth[0] += 1
            max_depth[0] = max(max_depth[0], depth[0])
            try:
                return orig_target_enemy(*args, **kwargs)
            finally:
                depth[0] -= 1

        task.target_enemy = wrapped_target_enemy
        task.next_frame = lambda: now.__setitem__(0, now[0] + 0.5)

        with patch('time.time', side_effect=lambda: now[0]):
            self.assertTrue(task.in_combat())

        self.assertEqual(max_depth[0], 1)
        task.handle_monthly_card.assert_called_once()
        self.assertAlmostEqual(now[0] - 1000.0, 3.0)

if __name__ == '__main__':
    unittest.main()

