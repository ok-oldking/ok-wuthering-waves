import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import src.task.AutoLoginTask as auto_login_module
from src.task.AutoLoginTask import AutoLoginTask, LOGIN_MONTHLY_CARD_WINDOW
from src.task.BaseWWTask import BaseWWTask


class TestAutoLogin(unittest.TestCase):
    def setUp(self):
        self.app = SimpleNamespace(logged_in=False)
        self.now = 100
        self.enterContext(patch.object(
            BaseWWTask, 'logged_in', property(lambda _: self.app.logged_in,
                                              lambda _, value: setattr(self.app, 'logged_in', value))))
        self.enterContext(patch.object(auto_login_module.time, 'monotonic', lambda: self.now))
        self.task = AutoLoginTask.__new__(AutoLoginTask)
        self.task.scene = Mock()
        self.task.scene.in_team.return_value = False
        self.task.login_screen_visible = False
        self.task.monthly_card_config = {'Check Monthly Card': True}
        self.task.handle_monthly_card = Mock(return_value=False)
        self.task.wait_login = Mock(return_value=False)

    def login(self):
        self.task.login_screen_visible = True
        self.task.run()
        self.task.scene.in_team.return_value = True
        self.task.run()
        self.assertTrue(self.app.logged_in)

    def test_monthly_card_after_world_appears_is_claimed_once(self):
        # The team was recognized first and the card then stayed on screen (#1936).
        self.login()
        self.task.run()
        self.task.handle_monthly_card.return_value = True
        self.now += 10
        self.assertTrue(self.task.run())
        self.task.run()
        self.assertEqual(2, self.task.handle_monthly_card.call_count)

    def test_check_stops_after_the_window(self):
        self.login()
        self.now += LOGIN_MONTHLY_CARD_WINDOW
        self.task.run()
        self.task.handle_monthly_card.assert_not_called()

    def test_login_finished_inside_wait_login_also_checks(self):
        self.task.login_screen_visible = True
        self.task.run()

        def finish():
            self.task.login_screen_visible = False
            self.app.logged_in = True
            return True

        self.task.wait_login.side_effect = finish
        self.task.run()
        self.task.run()
        self.task.handle_monthly_card.assert_called_once()

    def test_no_check_when_disabled_or_already_in_world(self):
        self.task.monthly_card_config['Check Monthly Card'] = False
        self.login()
        self.task.run()
        self.app.logged_in = False
        self.task.monthly_card_config['Check Monthly Card'] = True
        self.task.run()
        self.task.run()
        self.task.handle_monthly_card.assert_not_called()


if __name__ == '__main__':
    unittest.main()
