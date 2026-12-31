import unittest
from unittest.mock import Mock, call, patch

from ok import og

from src.task.DailyTask import DailyTask
from src.task.WWOneTimeTask import WWOneTimeTask


class TestDailyStartInRealm(unittest.TestCase):
    """A Daily Task that logs back in inside a realm leaves it before opening the guidebook (#1802)."""

    def make_task(self, screen):
        # screen: 'world', 'realm', 'dialog' (the realm's "Leave now?" over the team HUD) or 'unknown'.
        task = DailyTask.__new__(DailyTask)
        task.tr = str
        task.screen = screen
        task.log_info = Mock()
        task.in_world = lambda: task.screen == 'world'
        task.in_realm = lambda: task.screen == 'realm'
        task.find_one = lambda *args, **kwargs: 'confirm' if task.screen == 'dialog' else None
        task.actions = Mock()
        task.back = Mock(side_effect=lambda **kwargs: (task.actions.back(), setattr(task, 'screen', 'realm')))
        task.esc_world_confirm = Mock(
            side_effect=lambda: (task.actions.esc_world_confirm(), setattr(task, 'screen', 'world')))

        def wait_until(condition, time_out=0, raise_if_not_found=False, **kwargs):
            for _ in range(5):
                if condition():
                    return True
            return None

        task.wait_until = wait_until
        return task

    def test_open_world_start_does_nothing(self):
        task = self.make_task('world')
        task.leave_realm_after_login()
        self.assertEqual(task.actions.mock_calls, [])

    def test_realm_is_left(self):
        task = self.make_task('realm')
        task.leave_realm_after_login()
        self.assertEqual(task.actions.mock_calls, [call.esc_world_confirm()])
        self.assertEqual(task.screen, 'world')

    def test_dialog_over_the_hud_is_closed_before_leaving_the_realm(self):
        task = self.make_task('dialog')
        task.leave_realm_after_login()
        self.assertEqual(task.actions.mock_calls, [call.back(), call.esc_world_confirm()])
        self.assertEqual(task.screen, 'world')

    def test_unknown_hud_sends_no_keys_and_does_not_raise(self):
        task = self.make_task('unknown')
        task.leave_realm_after_login()
        self.assertEqual(task.actions.mock_calls, [])

    def test_daily_leaves_the_realm_between_login_and_guidebook(self):
        task = DailyTask.__new__(DailyTask)
        task.tr = str
        task.config = {}
        task.validate_additional_tasks = Mock()
        order = Mock()
        task.ensure_main = order.ensure_main
        task.leave_realm_after_login = order.leave_realm_after_login
        task.redeem_codes_once = order.redeem_codes_once
        task.claim_version_rewards = order.claim_version_rewards
        task.open_daily = order.open_daily
        order.open_daily.side_effect = RuntimeError('stop here')

        with patch.object(WWOneTimeTask, 'run'), patch.object(og, 'my_app', Mock()):
            with self.assertRaisesRegex(RuntimeError, 'stop here'):
                task.run()

        self.assertEqual(order.mock_calls, [
            call.ensure_main(time_out=180), call.leave_realm_after_login(), call.redeem_codes_once(),
            call.claim_version_rewards(), call.open_daily(),
        ])


if __name__ == '__main__':
    unittest.main()
