"""Device-switch path tests for the cloud input helpers.

These tests drive the real ``Globals`` binding (not a rebuilt instance) and
verify that switching back from the cloud browser to the local device stops
the page-cursor watch through the wrapped ``set_preferred_device`` entry point.
"""
import types
import unittest
from unittest.mock import Mock, patch

from ok import og

from src import cloud_input
from src.globals import Globals


class FakeDeviceManager:
    """Minimal stand-in for the framework DeviceManager."""

    def __init__(self, preferred):
        self.preferred = preferred
        self.set_preferred_calls = []

    def set_preferred_device(self, imei=None, index=-1):
        self.set_preferred_calls.append((imei, index))
        if imei is not None:
            self.preferred = {'device': imei}

    def get_preferred_device(self):
        return self.preferred


class TestGlobalsCloudSwitch(unittest.TestCase):
    def setUp(self):
        self.manager = FakeDeviceManager({'device': 'browser'})
        self.enterContext(patch.object(og, 'config', {'browser': {}}))
        self.enterContext(patch.object(
            og, 'global_config',
            types.SimpleNamespace(get_config=lambda name: {})))
        self.enterContext(patch.object(og, 'device_manager', self.manager))
        # No real browser capture in these tests.
        self.enterContext(patch.object(cloud_input, '_browser_capture', return_value=None))

        cloud_input._state['active'] = False
        cloud_input._state['init_context'] = None
        cloud_input._state['watch_thread'] = None
        cloud_input._state['stop_event'] = None

    def tearDown(self):
        cloud_input._stop_watch()

    def test_switching_back_from_browser_marks_inactive(self):
        # Browser device selected while Globals is constructed once.
        Globals(None)
        self.assertTrue(cloud_input._state['active'])
        self.assertTrue(self.manager._cloud_input_switch_bound)

        # The UI calls the wrapped entry to pick the local device. The same
        # Globals instance is kept; only the preferred device changes.
        self.manager.set_preferred_device(imei='windows')

        self.assertEqual([('windows', -1)], self.manager.set_preferred_calls)
        self.assertFalse(cloud_input._state['active'])
        self.assertIsNone(cloud_input._state['watch_thread'])

    def test_wrapper_is_installed_only_once(self):
        Globals(None)
        first_wrapper = self.manager.set_preferred_device
        # Re-running the binding must not replace the wrapper a second time.
        Globals._bind_cloud_input_switch(self.manager, cloud_input)
        self.assertIs(first_wrapper, self.manager.set_preferred_device)

    def test_missing_device_manager_leaves_helper_unbound(self):
        with patch.object(og, 'device_manager', None):
            Globals(None)
        self.assertFalse(hasattr(self.manager, '_cloud_input_switch_bound'))


if __name__ == '__main__':
    unittest.main()
