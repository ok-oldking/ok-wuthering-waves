import unittest
from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ok import og
from ok.device.DeviceManager import DeviceManager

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

    def test_cloud_opt_out_removes_browser_even_if_previously_selected(self):
        manager = DeviceManager.__new__(DeviceManager)
        manager.browser_config = self.config['browser']
        manager.config = {'preferred': 'browser'}
        manager.device_dict = {'pc': {'imei': 'pc', 'device': 'windows', 'connected': False}}
        manager.start = Mock()
        self.settings['Enable Cloud Game'] = False
        Globals(None)
        with patch('ok.device.DeviceManager.windows_graphics_available', return_value=True):
            manager.update_browser_device()
        manager.do_start(notify=False)
        self.assertEqual(['pc'], list(manager.device_dict))
        self.assertEqual('pc', manager.config['preferred'])
        self.assertEqual(self.config['windows'], config['windows'])

    def test_existing_cloud_settings_keep_browser_available(self):
        self.assertTrue(self.settings.pop('Enable Cloud Game'))
        Globals(None)
        self.assertEqual(self.config['browser']['url'], config['browser']['url'])

    def test_lost_pc_window_on_startup_prefers_pc_unless_browser_connected(self):
        for order in (('browser', 'pc'), ('pc', 'browser')):
            for connected in (False, True):
                with self.subTest(order=order, connected=connected):
                    manager = DeviceManager.__new__(DeviceManager)
                    manager.config = {'preferred': 'pc_123'}
                    manager.device_dict = {
                        key: {'imei': key, 'device': 'windows' if key == 'pc' else key,
                              'connected': key == 'browser' and connected}
                        for key in order
                    }
                    manager.start = Mock()
                    manager.do_start(notify=False)
                    manager.start.assert_called_once()
                    self.assertEqual('browser' if connected else 'pc', manager.config['preferred'])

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

    def test_mouse_lock_mode_is_mapped_for_the_framework(self):
        # The framework only reads the generic browser key; the option names and their meaning
        # stay here, so ok-script never has to know about 'Cloud Game'.
        expected = {
            'Real Pointer Lock': 'real',
            'Absolute Coordinates': 'off',
            'Fake Lock (legacy)': 'fake',
        }
        for option, mode in expected.items():
            with self.subTest(option=option):
                self.settings['Mouse Lock Mode'] = option
                Globals(None)
                self.assertEqual(self.config['browser']['pointer_lock_mode'], mode)

    def test_real_lock_is_refused_while_the_cursor_must_stay_visible(self):
        # A real lock hides the system cursor for the whole lock: honouring it while the user
        # turned the hide-cursor option off would make that switch look broken.
        self.settings['Mouse Lock Mode'] = 'Real Pointer Lock'
        self.settings['Hide System Cursor'] = False
        Globals(None)
        self.assertEqual(self.config['browser']['pointer_lock_mode'], 'off')
        self.settings['Hide System Cursor'] = True
        Globals(None)
        self.assertEqual(self.config['browser']['pointer_lock_mode'], 'real')

    def test_shipped_default_keeps_the_legacy_lock(self):
        # A real lock takes the system cursor for as long as it is held, so the new option must
        # not change what existing cloud users get after the update: legacy stays opt-out only.
        self.assertEqual(cloud_config_option.default_config['Mouse Lock Mode'], 'Fake Lock (legacy)')
        Globals(None)
        self.assertEqual(self.config['browser']['pointer_lock_mode'], 'fake')

    def test_unknown_mouse_lock_mode_leaves_the_framework_default(self):
        self.config['browser']['pointer_lock_mode'] = 'stale'
        self.settings['Mouse Lock Mode'] = 'something else'
        Globals(None)
        self.assertNotIn('pointer_lock_mode', self.config['browser'])

