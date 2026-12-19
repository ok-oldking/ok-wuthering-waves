"""Tests for the cloud input helpers added by this PR.

Loads src/cloud_input.py straight from the repo and mocks the `ok` package so
the logic can be tested without a full Windows runtime.
"""
import importlib.util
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


# Stub the `ok` package before loading cloud_input.
_fake_og = types.SimpleNamespace(executor=None)
ok_mod = types.ModuleType('ok')
ok_mod.Logger = Mock()
ok_mod.Logger.get_logger = Mock(return_value=Mock())
ok_mod.og = _fake_og
sys.modules['ok'] = ok_mod

ci = load_cloud_input()


class CloudInputConfigTest(unittest.TestCase):
    def test_defaults_are_on(self):
        _fake_og.executor = None
        self.assertTrue(ci._enabled(ci.KEY_HIDE_CURSOR, True))
        self.assertTrue(ci._enabled(ci.KEY_MIDDLE_NO_MOVE, True))

    def test_explicit_off_disables(self):
        cfg = {ci.KEY_HIDE_CURSOR: False, ci.KEY_MIDDLE_NO_MOVE: False}
        _fake_og.executor = types.SimpleNamespace(
            global_config=types.SimpleNamespace(
                get_config=lambda name: cfg if name == ci.CONFIG_NAME else {}))
        self.assertFalse(ci._enabled(ci.KEY_HIDE_CURSOR, True))
        self.assertFalse(ci._enabled(ci.KEY_MIDDLE_NO_MOVE, True))
        _fake_og.executor = None


class CursorTest(unittest.TestCase):
    def setUp(self):
        ci._state['cursor_hidden'] = False
        ci._state['hide_calls'] = 0

    def test_already_hidden_does_not_touch_counter(self):
        # GetCursorInfo reports hidden -> we claim ownership without ShowCursor calls.
        with patch.object(ci, '_cursor_visible', return_value=False):
            self.assertTrue(ci.hide_system_cursor())
        self.assertEqual(0, ci._state['hide_calls'])

    def test_hide_loops_until_os_reports_hidden(self):
        # First value is consumed by the initial "already hidden?" check;
        # then the loop checks before each ShowCursor call.
        visibility = iter([True, True, True, False])
        with patch.object(ci, '_cursor_visible', side_effect=lambda: next(visibility)):
            fake_user32 = Mock()
            with patch.object(ci.ctypes, 'windll', types.SimpleNamespace(user32=fake_user32), create=True):
                self.assertTrue(ci.hide_system_cursor())
        self.assertEqual(2, ci._state['hide_calls'])
        self.assertEqual(2, fake_user32.ShowCursor.call_count)

    def test_restore_undoes_exact_call_count(self):
        ci._state['cursor_hidden'] = True
        ci._state['hide_calls'] = 3
        fake_user32 = Mock()
        with patch.object(ci.ctypes, 'windll', types.SimpleNamespace(user32=fake_user32), create=True):
            self.assertTrue(ci.restore_system_cursor())
        self.assertEqual(3, fake_user32.ShowCursor.call_count)
        fake_user32.ShowCursor.assert_called_with(True)
        self.assertEqual(0, ci._state['hide_calls'])

    def test_restore_noop_when_not_hidden(self):
        self.assertFalse(ci.restore_system_cursor())


class MiddleClickTest(unittest.TestCase):
    def test_in_place_middle_click_no_move(self):
        task = Mock()
        self.assertTrue(ci.middle_click_in_place(task, down_time=0.2))
        task.mouse_down.assert_called_once_with(key='middle')
        task.mouse_up.assert_called_once_with(key='middle')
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
