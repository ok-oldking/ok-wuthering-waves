import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ok import og

from config import config, cloud_config_option
from src import cloud_compat
from src.globals import Globals
from src.task.BaseWWTask import BaseWWTask


class TestCloudCompat(unittest.TestCase):
    def setUp(self):
        self.settings = dict(cloud_config_option.default_config)
        self.config = deepcopy(config)
        self.enterContext(patch.multiple(
            og, config=self.config, my_app=SimpleNamespace(logged_in=True),
            global_config=SimpleNamespace(get_config={'Cloud Game': self.settings}.__getitem__)))
        self.clock = self.enterContext(patch.object(cloud_compat, 'monotonic', return_value=0))
        self.task = BaseWWTask.__new__(BaseWWTask)
        self.task._executor = Mock()
        self.device = self.task._executor.device_manager.get_preferred_device
        self.device.return_value = {'device': 'browser'}
        self.press = self.task._executor.interaction.back
        self.task.sleep = Mock(side_effect=self.advance)
        self.task.log_warning = Mock()
        self.task.log_debug = Mock()
        self.task.info_set = Mock()
        self.task.in_team_and_world = Mock(return_value=False)
        self.task.in_realm = Mock(return_value=False)
        self.task.wait_login = Mock(return_value=False)
        self.task.handle_monthly_card = Mock(return_value=False)
        self.task.handle_cloud_disconnect = Mock(return_value=False)

    def advance(self, seconds):
        self.clock.return_value += seconds

    def test_defaults_do_not_limit_back(self):
        self.assertIn(cloud_config_option, config['global_configs'])
        self.assertFalse(self.settings['Compat Mode'])
        self.assertEqual(self.config['browser']['resolution'], (1920, 1080))
        for _ in range(7):
            self.task.back()
        self.assertEqual(self.press.call_count, 7)

    def test_resolution_before_device_discovery_preserves_pc_checks(self):
        self.device.return_value = None
        self.settings['Compat Mode'] = True
        for value, size in cloud_compat.RESOLUTIONS.items():
            self.settings['Screen Resolution'] = value
            Globals(None)
            self.assertEqual(self.config['browser']['resolution'], size)
            self.assertEqual(self.config['supported_resolution'], config['supported_resolution'])
        self.device.assert_not_called()

    def test_resolution_independent_of_compat_mode(self):
        self.settings['Screen Resolution'] = '1600x900'
        Globals(None)
        self.settings['Screen Resolution'] = 'invalid'
        Globals(None)
        self.assertEqual(self.config['browser']['resolution'], (1600, 900))

    def test_switching_devices_limits_only_browser(self):
        self.settings['Compat Mode'] = True
        for device, expected in [('windows', 6), ('browser', 11), ('windows', 17)]:
            self.device.return_value = {'device': device}
            for _ in range(6):
                self.task.back()
            self.assertEqual(self.press.call_count, expected)
        self.task.log_warning.assert_called_once()

    def test_blocked_attempts_wait_and_do_not_spend_main_retries(self):
        self.settings['Compat Mode'] = True
        for _ in range(5):
            self.task.back()

        def poll(predicate, **kwargs):
            for _ in range(30):
                if predicate():
                    return True
            return False

        self.task.wait_until = poll
        self.task.in_team_and_world.side_effect = lambda: self.press.call_count == 8
        self.task.ensure_main()
        self.assertEqual(self.press.call_count, 8)
        self.assertGreaterEqual(self.clock.return_value, 16)
        self.task.log_warning.assert_called_once()

    def test_each_return_has_its_own_limit(self):
        self.settings['Compat Mode'] = True

        def poll(predicate, **kwargs):
            for _ in range(6):
                self.assertFalse(predicate())
            return False

        self.task.wait_until = poll
        for count in (3, 6):
            with self.assertRaisesRegex(Exception, 'Please start'):
                self.task.ensure_main()
            self.assertEqual(self.press.call_count, count)
            self.advance(10)

    def test_long_load_does_not_disable_back_for_the_rest_of_login(self):
        self.settings['Compat Mode'] = True
        self.task.logged_in = False

        def poll(predicate, **kwargs):
            for _ in range(40):
                if predicate():
                    return True
            return False

        self.task.wait_until = poll
        self.task.in_team_and_world.side_effect = lambda: self.press.call_count == 4
        self.task.ensure_main()
        self.assertGreaterEqual(self.clock.return_value, 15)
        self.assertEqual(self.press.call_count, 4)

    def test_esc_disabled(self):
        self.settings['Compat Mode'] = True
        self.task.wait_until = lambda predicate, **kwargs: predicate() or predicate()
        self.task.in_team_and_world.side_effect = [False, True]
        self.task.ensure_main(esc=False)
        self.press.assert_not_called()
