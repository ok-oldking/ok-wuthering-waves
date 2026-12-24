import unittest
from unittest.mock import Mock, call, patch

from ok import TaskDisabledException

from src.task.FarmEchoTask import FarmEchoTask


def make_task(config=None):
    task = FarmEchoTask.__new__(FarmEchoTask)
    task.tr = str
    task.config = config or {}
    task.info = {}
    task.combat_wait_time = 0
    task.bypass_end_wait = True
    task._in_realm = False
    task._has_treasure = False
    task._just_entered_boss_realm = True
    task.is_revived = False
    task.yolo_time_out = 8
    task.yolo_threshold = 0.5
    task.logger = Mock()
    for name in (
        'in_realm', 'manage_boss_parameters', 'init_parameters', 'teleport_to_boss_enabled',
        'teleport_to_configured_boss_and_prepare', 'in_realm_check', 'manage_boss_interactions',
        'in_combat', 'check_boss_name', 'combat_once', 'pick_echo', 'middle_click',
        'yolo_find_echo', 'run_in_circle_to_find_echo', 'walk_find_echo', 'incr_drop',
        'sleep', 'log_info', 'log_debug'
    ):
        setattr(task, name, Mock())
    task.in_realm.return_value = False
    task.teleport_to_boss_enabled.return_value = False
    task.in_combat.return_value = True
    return task


class TestFarmEchoPickup(unittest.TestCase):

    def test_pick_echo_on_face_skips_middle_click(self):
        task = make_task({"Repeat Farm Count": 1})
        task.pick_echo.return_value = True

        task.do_run()

        task.pick_echo.assert_called_once()
        task.middle_click.assert_not_called()
        task.incr_drop.assert_called_once_with(True)

    def test_pick_echo_failure_triggers_middle_click_before_movement(self):
        task = make_task({"Repeat Farm Count": 1, "Echo Pickup Method": "Run in Circle"})
        task.pick_echo.return_value = False
        task.run_in_circle_to_find_echo.return_value = True
        steps = Mock()
        steps.attach_mock(task.middle_click, 'middle_click')
        steps.attach_mock(task.run_in_circle_to_find_echo, 'run_in_circle_to_find_echo')

        task.do_run()

        self.assertEqual(
            [call.middle_click(after_sleep=0.2), call.run_in_circle_to_find_echo(circle_count=2)],
            steps.mock_calls
        )
        task.incr_drop.assert_called_once_with(True)

    def test_pick_echo_failure_triggers_middle_click_before_yolo(self):
        task = make_task({"Repeat Farm Count": 1, "Echo Pickup Method": "Yolo"})
        task.pick_echo.return_value = False
        task.yolo_find_echo.return_value = (True, False)
        steps = Mock()
        steps.attach_mock(task.middle_click, 'middle_click')
        steps.attach_mock(task.yolo_find_echo, 'yolo_find_echo')

        task.do_run()

        self.assertEqual(
            [
                call.middle_click(after_sleep=0.2),
                call.yolo_find_echo(turn=False, use_color=False, time_out=8, threshold=0.5)
            ],
            steps.mock_calls
        )
        task.incr_drop.assert_called_once_with(True)


class TestFenricoWalk(unittest.TestCase):
    def setUp(self):
        self.now = 0
        clock = patch('src.task.FarmEchoTask.time')
        clock.start().monotonic.side_effect = lambda: self.now
        self.addCleanup(clock.stop)
        task = self.task = make_task({'Boss': 'Fenrico', 'Echo Pickup Method': 'Walk'})
        task._in_realm = True
        task.in_combat.return_value = False
        task.absorb_echo_text = Mock(return_value='Absorb')
        task.find_f_with_text = Mock(return_value=False)
        task.handle_claim_button = Mock(return_value=False)
        task.send_key = Mock()
        task.send_key_down = Mock()
        task.send_key_up = Mock()
        task.wait_until = self.wait

    def wait(self, check, time_out, settle_time):
        self.assertGreater(time_out, 0)
        self.assertLessEqual(time_out, 10 - self.now)
        self.assertEqual(settle_time, 0)
        end = self.now + time_out
        while self.now < end:
            self.now = min(end, self.now + .25)
            if result := check():
                return result

    def test_distant_echo_stops_movement_before_interaction(self):
        task = self.task
        task.find_f_with_text.side_effect = lambda target_text: target_text == 'Absorb' and self.now >= 6
        actions = Mock()
        for name in ('send_key_down', 'send_key_up', 'send_key'):
            actions.attach_mock(getattr(task, name), name)
        self.assertTrue(task._walk_for_farm_echo())
        self.assertEqual(actions.mock_calls, [call.send_key_down('w'), call.send_key_up('w'), call.send_key('f')])

    def test_echo_on_return_leg(self):
        self.task.find_f_with_text.side_effect = lambda target_text: self.now >= 8
        self.assertTrue(self.task._walk_for_farm_echo())
        self.assertEqual(self.task.send_key_up.call_args_list, [call('w'), call('s')])
        self.task.send_key.assert_called_once_with('f')

    def test_no_echo_or_vanishing_prompt_never_presses_f(self):
        self.task.find_f_with_text.side_effect = lambda target_text: self.now == 7
        self.assertFalse(self.task._walk_for_farm_echo())
        self.assertEqual(self.now, 10)
        self.task.send_key.assert_not_called()

    def test_combat_interrupts_search(self):
        self.task.in_combat.side_effect = lambda: self.now >= 1
        self.assertFalse(self.task._walk_for_farm_echo())
        self.task.send_key_up.assert_called_once_with('w')
        self.task.send_key.assert_not_called()

    def test_cancelled_task_releases_key_even_if_normal_key_up_is_blocked(self):
        self.task._executor = Mock()
        self.task.wait_until = Mock(side_effect=TaskDisabledException)
        self.task.send_key_up.side_effect = TaskDisabledException
        with self.assertRaises(TaskDisabledException):
            self.task._walk_for_farm_echo()
        self.task.executor.interaction.send_key_up.assert_called_once_with('w')

    def test_fallback_for_other_boss_world_or_unsupported_language(self):
        for realm, boss, target in ((True, 'Other', 'Absorb'), (False, 'Fenrico', 'Absorb'),
                                    (True, 'Fenrico', None)):
            with self.subTest(realm=realm, boss=boss, target=target):
                self.task._in_realm = realm
                self.task.config['Boss'] = boss
                self.task.absorb_echo_text.return_value = target
                self.task.walk_find_echo.reset_mock()
                self.task._walk_for_farm_echo()
                self.task.walk_find_echo.assert_called_once_with()
                self.task.send_key_down.assert_not_called()


if __name__ == '__main__':
    unittest.main()
