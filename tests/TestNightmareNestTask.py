import re
import unittest
from unittest.mock import Mock

from src.task.BaseCombatTask import CharRevivedException
from src.task.NightmareNestTask import NestTarget, NightmareNestTask


class FakeBox:

    def __init__(self, name, x=0, y=0, width=20, height=10):
        self.name = name
        self.x = x
        self.y = y
        self.width = width
        self.height = height


class TestNightmareNestTask(unittest.TestCase):

    def make_combat_task(self, *, team=False):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.tr = str
        task._capture_mode = False
        task._capture_success = False
        task._unreachable_nests = set()
        task._nest_deaths = {}
        task._nest_tab_of_current_nest = 'go_nest'
        for name in ('click', 'sleep', 'send_key', 'run_until', 'log_info', 'ensure_main', 'openF2Book', 'open_boss_book',
                     'click_team_challenge', 'wait_in_team_and_world', 'esc_world_confirm'):
            setattr(task, name, Mock())
        task.wait_feature = Mock(return_value=FakeBox('team_close' if team else 'fast_travel_custom'))
        task._travel_to_nest_or_skip = Mock(return_value=True)
        task.find_f_with_text = Mock(return_value=False)
        task.walk_find_echo = Mock(return_value=False)
        task.yolo_find_echo = Mock(return_value=(False, False))
        task.wait_combat = Mock(return_value=True)
        task.combat_once = Mock(return_value=True)
        return task

    def test_nest_is_checked_before_nightmare_changes_book_scroll(self):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.tr = str
        task.config = {'Which to Farm': ['Nightmare Purification', 'Tacet Discord Nest']}
        task._init_queue()
        self.assertEqual(['go_nest', 'go_nest_scroll', 'go_nightmare', 'go_nightmare_scroll'],
                         [action.__name__ for action in task.queues])

    def test_capture_success_clears_combat_before_post_combat_waits(self):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.tr = str
        task._capture_mode = True
        task._in_combat = True
        picked = []

        task.pick_f = lambda handle_claim=True: picked.append(handle_claim)
        task.has_echo_notification = lambda: True

        def reset_to_false(reason=''):
            task._in_combat = False
            task.out_of_combat_reason = reason
            return False

        task.reset_to_false = reset_to_false

        self.assertFalse(task.on_combat_check())
        self.assertEqual([False], picked)
        self.assertFalse(task._in_combat)
        self.assertEqual('echo captured', task.out_of_combat_reason)

    def test_combat_nest_rechecks_after_pickup_in_team_and_open_world(self):
        for feature_name in ('team_close', 'team_start_challenge', 'fast_travel_custom'):
            with self.subTest(feature_name=feature_name):
                task = NightmareNestTask.__new__(NightmareNestTask)
                task.tr = str
                task._capture_mode = False
                task._capture_success = False
                combat_calls = []
                pickup_calls = []
                combat_results = iter([True, False])

                task.click = lambda *args, **kwargs: None
                task.wait_feature = lambda *args, **kwargs: FakeBox(feature_name)
                task.click_team_challenge = lambda: None
                task.wait_in_team_and_world = lambda *args, **kwargs: True
                task._travel_to_nest_or_skip = lambda nest: True
                task.sleep = lambda *args, **kwargs: None
                task.find_f_with_text = lambda: False
                task.run_until = lambda *args, **kwargs: None
                task.combat_once = lambda **kwargs: combat_calls.append(kwargs) or True
                task.walk_find_echo = lambda **kwargs: pickup_calls.append(kwargs) or True
                task.wait_combat = lambda **kwargs: next(combat_results)
                task.log_info = lambda *args, **kwargs: None
                task.send_key = lambda *args, **kwargs: None
                task.esc_world_confirm = lambda *args, **kwargs: None

                task.combat_nest(FakeBox('nest'))

                self.assertEqual([10, 1], [call['wait_combat_time'] for call in combat_calls])
                self.assertEqual(2, len(pickup_calls))

    def test_entry_prompt_cannot_keep_sending_f_forever(self):
        for stuck in (True, False):
            with self.subTest(stuck=stuck):
                task = self.make_combat_task()
                task.find_f_with_text.side_effect = [True] * 5 + [stuck]
                task.walk_find_echo.return_value = True
                task.wait_combat.return_value = False
                nest = NestTarget(FakeBox('0/48'), 'go_nest:48:12')

                task.combat_nest(nest)

                self.assertEqual(5, task.send_key.call_count)
                self.assertEqual(stuck, nest.cache_key in task._unreachable_nests)
                self.assertEqual(0 if stuck else 1, task.combat_once.call_count)

    def test_stalled_pickup_stops_reteleporting_and_next_nest_can_finish(self):
        task = self.make_combat_task()
        first = NestTarget(FakeBox('0/48'), 'go_nest:48:12')
        second = NestTarget(FakeBox('0/48'), 'go_nest:48:20')
        task.combat_once.side_effect = [True] * 5

        task.combat_nest(first)

        self.assertEqual({first.cache_key}, task._unreachable_nests)
        self.assertEqual(3, task.openF2Book.call_count)
        self.assertEqual(4, task.combat_once.call_count)
        self.assertFalse(task._capture_success)

        task.wait_combat.return_value = False
        task.walk_find_echo.side_effect = [False, True]
        task.combat_nest(second)

        self.assertEqual(4, task.openF2Book.call_count)
        self.assertTrue(task._capture_success)
        self.assertEqual({first.cache_key}, task._unreachable_nests)
        task.esc_world_confirm.assert_not_called()

    def test_continuous_combat_after_successful_pickup_is_bounded(self):
        for team in (False, True):
            with self.subTest(team=team):
                task = self.make_combat_task(team=team)
                task.max_combat_rounds = 3
                task.combat_once.side_effect = [True] * 3
                task.walk_find_echo.return_value = True
                nest = NestTarget(FakeBox('0/36'), 'nest:36:10')

                task.combat_nest(nest)

                self.assertEqual(3, task.combat_once.call_count)
                self.assertIn(nest.cache_key, task._unreachable_nests)
                self.assertEqual(int(team), task.esc_world_confirm.call_count)
                task.openF2Book.assert_not_called()

    def test_last_wave_in_largest_nest_can_finish_without_being_skipped(self):
        task = self.make_combat_task(team=True)
        task.walk_find_echo.return_value = True
        task.wait_combat.side_effect = [True] * 47 + [False]
        nest = NestTarget(FakeBox('0/48'), 'go_nightmare:48:10')

        task.combat_nest(nest)

        self.assertEqual(48, task.combat_once.call_count)
        self.assertTrue(task._capture_success)
        self.assertNotIn(nest.cache_key, task._unreachable_nests)
        task.esc_world_confirm.assert_called_once()

    def test_reopening_book_on_unchanged_zero_row_advances_to_next_nest(self):
        task = self.make_combat_task()
        task.config = {'Which to Farm': ['Tacet Discord Nest']}
        task._init_queue()
        task.count_re = re.compile(r"(\d{1,2})/(\d{1,2})")
        task.height_of_screen = lambda value: 1000 * value
        task.width_of_screen = lambda value: 2000 * value
        task.ocr = Mock(side_effect=[[FakeBox('0/36', y=200), FakeBox('0/36', y=300)] for _ in range(5)])
        task.combat_once.return_value = False
        task.wait_combat.return_value = False

        for _ in range(3):
            nest = task.get_nest_to_go()
            self.assertEqual('go_nest:36:10', nest.cache_key)
            task.combat_nest(nest)

        self.assertEqual('go_nest:36:15', task.get_nest_to_go().cache_key)
        self.assertEqual({'go_nest:36:10'}, task._unreachable_nests)

        task._unreachable_nests.clear()
        task._init_queue()
        self.assertEqual('go_nest:36:10', task.get_nest_to_go().cache_key)

    def test_team_screen_is_detected_when_close_button_is_hovered(self):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.tr = str
        task._capture_mode = False
        task._capture_success = False
        challenge_clicks = []
        probes = []

        def wait_feature(features, **kwargs):
            probes.append(list(features))
            return FakeBox('team_start_challenge')

        task.click = lambda *args, **kwargs: None
        task.wait_feature = wait_feature
        task.click_team_challenge = lambda: challenge_clicks.append(True)
        task.wait_in_team_and_world = lambda *args, **kwargs: True
        task.combat_once = lambda **kwargs: False
        task.sleep = lambda *args, **kwargs: None
        task.walk_find_echo = lambda **kwargs: True
        task.wait_combat = lambda **kwargs: False
        task._should_continue_combat_after_pickup = lambda: False
        task.log_info = lambda *args, **kwargs: None
        task.esc_world_confirm = lambda *args, **kwargs: None

        task.combat_nest(FakeBox('nest'))

        self.assertIn('team_close', probes[0])
        self.assertIn('team_start_challenge', probes[0])
        self.assertEqual([True], challenge_clicks)

    def test_capture_mode_does_not_check_combat_after_pickup(self):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.tr = str
        task._capture_mode = True
        task.wait_combat = lambda **kwargs: self.fail('capture mode should leave after obtaining an echo')

        self.assertFalse(task._should_continue_combat_after_pickup())

    def test_unreachable_nest_is_cached_when_travel_does_not_enter_world(self):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.tr = str
        task._unreachable_nests = set()
        backs = []
        clicks = []
        wait_timeouts = []
        world_waits = []
        travel = FakeBox('fast_travel_custom')

        task.wait_until = lambda *args, **kwargs: wait_timeouts.append(kwargs['time_out']) or travel
        task.find_one = lambda name, **kwargs: travel if name == travel.name else None
        task.click = lambda box, **kwargs: clicks.append((box, kwargs))
        task.wait_in_team_and_world = lambda *args, **kwargs: world_waits.append(kwargs) or False
        task.back = lambda *args, **kwargs: backs.append(kwargs)
        task.log_info = lambda *args, **kwargs: None

        target = NestTarget(object(), 'go_nightmare:36:0.205')

        self.assertFalse(task._travel_to_nest_or_skip(target))
        self.assertIn(target.cache_key, task._unreachable_nests)
        self.assertEqual([1], wait_timeouts)
        self.assertEqual([(travel, {'after_sleep': 1})], clicks)
        self.assertEqual([], world_waits)
        self.assertEqual([{'after_sleep': 1}], backs)

    def test_nest_is_skipped_after_max_deaths(self):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.tr = str
        task._capture_mode = False
        task._capture_success = False
        task._unreachable_nests = set()
        task._nest_deaths = {}
        logs = []

        def combat_once(**kwargs):
            raise CharRevivedException('char dead')

        task.click = lambda *args, **kwargs: None
        task.wait_feature = lambda *args, **kwargs: FakeBox('team_close')
        task.click_team_challenge = lambda: None
        task.wait_in_team_and_world = lambda *args, **kwargs: True
        task.combat_once = combat_once
        task.log_info = lambda message, **kwargs: logs.append(message)
        nest = NestTarget(object(), 'go_nest:36:10')

        for _ in range(NightmareNestTask.max_nest_deaths - 1):
            task.combat_nest(nest)
            self.assertNotIn(nest.cache_key, task._unreachable_nests)
        task.combat_nest(nest)

        self.assertIn(nest.cache_key, task._unreachable_nests)
        self.assertIn('nightmare nest: died 3 times, skip this run: go_nest:36:10', logs)

    def test_travel_waits_up_to_120_seconds_for_loading(self):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.tr = str
        task._unreachable_nests = set()
        travel = FakeBox('fast_travel_custom')
        world_waits = []

        task.wait_until = lambda *args, **kwargs: travel
        task.find_one = lambda *args, **kwargs: None
        task.click = lambda *args, **kwargs: None
        task.wait_in_team_and_world = lambda *args, **kwargs: world_waits.append(kwargs) or True

        self.assertTrue(task._travel_to_nest_or_skip(NestTarget(object(), 'go_nest:36:10')))
        self.assertEqual([{'time_out': 120, 'raise_if_not_found': False}], world_waits)

    def test_find_nest_skips_cached_unreachable_row(self):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.tr = str
        task.count_re = re.compile(r"(\d{1,2})/(\d{1,2})")
        task.queues = [lambda: None]
        task._unreachable_nests = {'<lambda>:36:10'}
        task._nest_visits = {}
        task.log_info = lambda *args, **kwargs: None
        task.height_of_screen = lambda value: 1000 * value
        task.width_of_screen = lambda value: 2000 * value
        ocr_calls = []

        count_boxes = [
            FakeBox('0/36', y=200),
            FakeBox('0/36', y=300),
        ]

        def ocr(*args, **kwargs):
            ocr_calls.append((args, kwargs))
            return count_boxes

        task.ocr = ocr

        target = task.find_nest()

        self.assertIsInstance(target, NestTarget)
        self.assertIs(target.box, count_boxes[1])
        self.assertEqual('<lambda>:36:15', target.cache_key)
        self.assertEqual(1800, target.box.x)
        self.assertEqual(1, len(ocr_calls))

    def test_cache_key_ignores_small_ocr_position_jitter(self):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.tr = str
        task.queues = [lambda: None]
        task.height_of_screen = lambda value: 1000 * value

        first = task._make_nest_cache_key(FakeBox('0/36', y=200), '36')
        shifted = task._make_nest_cache_key(FakeBox('0/36', y=202), '36')

        self.assertEqual(first, shifted)


if __name__ == '__main__':
    unittest.main()
