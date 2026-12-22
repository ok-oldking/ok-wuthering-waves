"""Follow the real preferred-device selection without replacing framework methods."""
import asyncio
import unittest
from unittest.mock import AsyncMock, Mock, patch

from ok import og
from ok.device.DeviceManager import DeviceManager
from ok.device.capture_methods.browser import BrowserCaptureMethod
from src import cloud_input
from src.globals import Globals


class TestGlobalsCloudSwitch(unittest.TestCase):
    def setUp(self):
        self.manager = DeviceManager.__new__(DeviceManager)
        self.manager.config = {'preferred': 'browser'}
        self.manager.device_dict = {key: {'device': key, 'imei': key} for key in ('browser', 'windows')}
        self.manager.start = Mock()
        self.settings = {}
        config = Mock()
        config.get_config.return_value = self.settings
        self.enterContext(patch.multiple(og, config={'browser': {'url': 'about:blank'}},
                                         global_config=config, device_manager=self.manager))
        self.capture = Mock(spec=BrowserCaptureMethod)
        self.capture.loop = Mock()
        self.capture.loop.is_closed.return_value = False
        self.capture.run_in_loop = asyncio.run
        self.capture.page = Mock()
        self.capture.page.evaluate = AsyncMock(return_value=True)
        self.capture.page.is_closed.return_value = False
        self.manager.capture_method = self.capture

    def test_globals_starts_monitor_with_app_exit_signal(self):
        exit_event = Mock()
        with patch('src.cloud_window.monitor_cloud_window'), patch.object(cloud_input, 'monitor_cloud_cursor') as start:
            Globals(exit_event)
        start.assert_called_once_with(exit_event)

    def test_switch_to_local_restores_previous_page(self):
        cursor = cloud_input.CloudCursor()
        cursor.sync()
        self.capture.page.evaluate.assert_awaited_once_with(cloud_input.HIDE_CURSOR_JS)
        self.manager.set_preferred_device(imei='windows')
        self.manager.capture_method = None
        cursor.sync()
        self.capture.page.evaluate.assert_awaited_with(cloud_input.REMOVE_CURSOR_JS)
        self.assertIsNone(cursor.current)

    def test_late_capture_and_live_setting_changes(self):
        cursor = cloud_input.CloudCursor()
        self.manager.capture_method = None
        cursor.sync()
        self.manager.capture_method = self.capture
        self.settings[cloud_input.KEY_HIDE_CURSOR] = False
        cursor.sync()
        self.capture.page.evaluate.assert_not_called()
        self.settings[cloud_input.KEY_HIDE_CURSOR] = True
        cursor.sync()
        self.capture.page.evaluate.assert_awaited_once_with(cloud_input.HIDE_CURSOR_JS)
        self.settings[cloud_input.KEY_HIDE_CURSOR] = False
        cursor.sync()
        self.capture.page.evaluate.assert_awaited_with(cloud_input.REMOVE_CURSOR_JS)
