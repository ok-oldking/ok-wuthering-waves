"""Tests for the cloud input helpers added by this PR.

Loads src/cloud_input.py straight from the repo and mocks the `ok` package so
the logic can be tested without a full runtime.
"""
import importlib.util
import os
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]


def load_cloud_input():
    spec = importlib.util.spec_from_file_location('_cloud_input_pr_test', ROOT / 'src/cloud_input.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# Stub the `ok` package before loading cloud_input (it does `from ok import Logger`).
_ok_logger = Mock()
_ok_logger.get_logger = Mock(return_value=Mock())
_fake_og = types.SimpleNamespace(executor=None)
if 'ok' not in sys.modules:
    ok_mod = types.ModuleType('ok')
    ok_mod.Logger = Mock()
    ok_mod.Logger.get_logger = Mock(return_value=Mock())
    ok_mod.og = _fake_og
    sys.modules['ok'] = ok_mod

ci = load_cloud_input()


class CloudInputConfigTest(unittest.TestCase):
    def test_defaults_are_on(self):
        _fake_og.executor = None  # no config -> defaults
        self.assertTrue(ci._setting_enabled(ci.KEY_HIDE_CURSOR, True))
        self.assertTrue(ci._setting_enabled(ci.KEY_MIDDLE_NO_MOVE, True))

    def test_explicit_off_disables(self):
        cfg = {ci.KEY_HIDE_CURSOR: False, ci.KEY_MIDDLE_NO_MOVE: False}
        _fake_og.executor = types.SimpleNamespace(
            global_config=types.SimpleNamespace(
                get_config=lambda name: cfg if name == ci.CONFIG_NAME else {}))
        self.assertFalse(ci._setting_enabled(ci.KEY_HIDE_CURSOR, True))
        self.assertFalse(ci._setting_enabled(ci.KEY_MIDDLE_NO_MOVE, True))
        _fake_og.executor = None


class CursorRefcountTest(unittest.TestCase):
    def setUp(self):
        ci._state['cursor_hidden'] = False
        ci._registered_atexit = False

    def test_hide_then_restore_are_paired(self):
        fake_user32 = Mock()
        fake_user32.ShowCursor = Mock(side_effect=[-1, 1])  # first hide, then restore
        fake_windll = types.SimpleNamespace(user32=fake_user32)
        with patch.object(ci.ctypes, 'windll', fake_windll, create=True):
            self.assertTrue(ci.hide_system_cursor())
            self.assertTrue(ci._state['cursor_hidden'])
            self.assertTrue(ci.restore_system_cursor())
            self.assertFalse(ci._state['cursor_hidden'])
        self.assertEqual(2, fake_user32.ShowCursor.call_count)
        fake_user32.ShowCursor.assert_any_call(False)
        fake_user32.ShowCursor.assert_any_call(True)

    def test_hide_is_idempotent(self):
        fake_user32 = Mock()
        fake_user32.ShowCursor = Mock(return_value=-1)
        fake_windll = types.SimpleNamespace(user32=fake_user32)
        with patch.object(ci.ctypes, 'windll', fake_windll, create=True):
            ci.hide_system_cursor()
            ci.hide_system_cursor()
        self.assertEqual(1, fake_user32.ShowCursor.call_count)

    def test_restore_noop_when_not_hidden(self):
        self.assertFalse(ci.restore_system_cursor())


class MiddleClickTest(unittest.TestCase):
    def test_in_place_middle_click_no_move(self):
        task = Mock()
        self.assertTrue(ci.middle_click_in_place(task, down_time=0.2))
        task.mouse_down.assert_called_once_with(key='middle', name='center_camera_in_place')
        task.mouse_up.assert_called_once_with(key='middle')
        # Crucially: no click()/move call that would move the CDP mouse.
        task.click.assert_not_called()

    def test_disabled_falls_back(self):
        cfg = {ci.KEY_MIDDLE_NO_MOVE: False}
        _fake_og.executor = types.SimpleNamespace(
            global_config=types.SimpleNamespace(
                get_config=lambda name: cfg if name == ci.CONFIG_NAME else {}))
        try:
            self.assertFalse(ci.middle_click_in_place(Mock()))
        finally:
            _fake_og.executor = None


if __name__ == '__main__':
    unittest.main()
