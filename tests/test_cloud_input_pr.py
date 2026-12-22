"""Tests for the cloud input helpers added by this PR.

The ``ok`` package stub is installed per-test through ``patch.dict`` on
``sys.modules`` and restored in tearDown, so tests never leak module
replacements into the rest of the suite.
"""
import asyncio
import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, Mock, call, patch

ROOT = Path(__file__).resolve().parents[1]


def _load_cloud_input():
    spec = importlib.util.spec_from_file_location('_cloud_input_pr_test', ROOT / 'src' / 'cloud_input.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _make_ok_module(executor=None, device_manager=None):
    ok_mod = types.ModuleType('ok')
    logger_mock = Mock()
    logger_mock.get_logger = Mock(return_value=Mock())
    ok_mod.Logger = logger_mock
    ok_mod.og = types.SimpleNamespace(executor=executor, device_manager=device_manager)
    return ok_mod


class FakeCapture:
    """Stand-in for the framework BrowserCaptureMethod.

    ``run_in_loop`` drives the coroutine to completion on the test thread; the
    context/page mocks expose async methods so the awaited calls resolve.
    """

    def __init__(self, with_page=True):
        self.browser = Mock()
        self.browser.add_init_script = AsyncMock()
        self.page = Mock() if with_page else None
        if with_page:
            self.page.is_closed.return_value = False
            self.page.evaluate = AsyncMock()

    def run_in_loop(self, coro):
        asyncio.run(coro)


class CloudInputTestBase(unittest.TestCase):
    def setUp(self):
        self._patched = patch.dict(sys.modules, {'ok': _make_ok_module()})
        self._patched.start()
        self.ci = _load_cloud_input()

    def tearDown(self):
        self.ci._stop_watch()
        self._patched.stop()

    def _configure(self, cfg):
        sys.modules['ok'].og.executor = types.SimpleNamespace(
            global_config=types.SimpleNamespace(
                get_config=lambda name: cfg if name == self.ci.CONFIG_NAME else {}))


class CloudInputConfigTest(CloudInputTestBase):
    def test_defaults_are_on(self):
        self.assertTrue(self.ci._enabled(self.ci.KEY_HIDE_CURSOR, True))
        self.assertTrue(self.ci._enabled(self.ci.KEY_MIDDLE_NO_MOVE, True))

    def test_explicit_off_disables(self):
        self._configure({self.ci.KEY_HIDE_CURSOR: False,
                         self.ci.KEY_MIDDLE_NO_MOVE: False})
        self.assertFalse(self.ci._enabled(self.ci.KEY_HIDE_CURSOR, True))
        self.assertFalse(self.ci._enabled(self.ci.KEY_MIDDLE_NO_MOVE, True))


class CursorInjectTest(CloudInputTestBase):
    def test_hide_script_waits_for_document_root(self):
        # Regression: add_init_script runs at document-start when
        # document.documentElement can still be null. The old script set its
        # guard flag before install(), so the appendChild TypeError aborted the
        # init script and later evaluate() calls short-circuited without ever
        # installing cursor:none.
        js = self.ci.HIDE_CURSOR_JS
        self.assertNotIn('if (window.__okHideCursor === undefined)', js)
        self.assertIn('if (install())', js)
        self.assertIn('DOMContentLoaded', js)
        self.assertIn('readystatechange', js)
        self.assertIn('cursor: none !important', js)

    def test_hide_script_honors_persisted_disabled_flag(self):
        # The context init script still runs on future navigation. After the
        # user/device switched away, the persisted disabled flag must make it
        # bail out instead of re-installing cursor:none.
        js = self.ci.HIDE_CURSOR_JS
        self.assertIn('__okHideCursorDisabled', js)
        self.assertIn('localStorage.getItem', js)
        self.assertIn('localStorage.removeItem', js)

    def test_remove_script_disconnects_watcher_and_detaches_listeners(self):
        js = self.ci.REMOVE_CURSOR_JS
        # The watcher is disconnected before the DOM is touched, so its own
        # mutation cannot re-add the style.
        self.assertIn('__okHideCursorObserver', js)
        self.assertIn('disconnect()', js)
        # Retained readiness/lock handlers are actually removed.
        self.assertIn('__okHideCursorHandlers', js)
        self.assertIn('removeEventListener', js)
        # The disabled state persists across reloads / future init scripts.
        self.assertIn('__okHideCursorDisabled', js)
        self.assertIn('localStorage.setItem', js)

    def test_remove_script_clears_all_guard_flags(self):
        js = self.ci.REMOVE_CURSOR_JS
        self.assertIn('__okHideCursor = undefined', js)
        self.assertIn('__okHideCursorObserved = undefined', js)
        self.assertIn('__okHideCursorListening = undefined', js)

    def test_sync_injects_hide_script_on_browser(self):
        cap = FakeCapture()
        with patch.object(self.ci, '_browser_capture', return_value=cap):
            state = self.ci.sync_for_device({'device': 'browser'})

        self.assertTrue(state['cursor_active'])
        cap.browser.add_init_script.assert_called_once()
        # An explicit apply clears the persisted disabled flag, then installs.
        cap.page.evaluate.assert_has_calls(
            [call(self.ci.CLEAR_DISABLED_JS), call(self.ci.HIDE_CURSOR_JS)],
            any_order=False)
        self.assertTrue(self.ci._state['active'])

    def test_init_script_registered_once_per_context(self):
        cap = FakeCapture()
        with patch.object(self.ci, '_browser_capture', return_value=cap):
            self.ci.sync_for_device({'device': 'browser'})
            self.ci.sync_for_device({'device': 'browser'})
        self.assertEqual(1, cap.browser.add_init_script.call_count)

    def test_no_capture_yet_starts_watch_without_error(self):
        with patch.object(self.ci, '_browser_capture', return_value=None):
            state = self.ci.sync_for_device({'device': 'browser'})
        self.assertTrue(state['cursor_active'])
        self.assertTrue(self.ci._state['watch_thread'].is_alive())

    def test_disabled_cursor_skips_injection(self):
        self._configure({self.ci.KEY_HIDE_CURSOR: False})
        cap = FakeCapture()
        with patch.object(self.ci, '_browser_capture', return_value=cap):
            state = self.ci.sync_for_device({'device': 'browser'})
        self.assertTrue(state['cursor_active'])
        cap.browser.add_init_script.assert_not_called()
        cap.page.evaluate.assert_not_called()

    def test_leaving_browser_reverts_page_and_stops_watch(self):
        cap = FakeCapture()
        with patch.object(self.ci, '_browser_capture', return_value=cap):
            self.ci.sync_for_device({'device': 'browser'})
            state = self.ci.sync_for_device({'device': 'windows'})

        self.assertFalse(state['cursor_active'])
        cap.page.evaluate.assert_any_call(self.ci.REMOVE_CURSOR_JS)
        self.assertFalse(self.ci._state['active'])
        self.assertIsNone(self.ci._state['watch_thread'])


class MiddleClickTest(CloudInputTestBase):
    def test_in_place_middle_click_no_move(self):
        task = Mock()
        self.assertTrue(self.ci.middle_click_in_place(task, down_time=0.2))
        task.mouse_down.assert_called_once_with(key='middle')
        task.mouse_up.assert_called_once_with(key='middle')
        task.click.assert_not_called()

    def test_disabled_does_not_click(self):
        self._configure({self.ci.KEY_MIDDLE_NO_MOVE: False})
        task = Mock()
        self.assertFalse(self.ci.middle_click_in_place(task))
        task.mouse_down.assert_not_called()
        task.mouse_up.assert_not_called()
        task.click.assert_not_called()

    def test_releases_middle_when_stopped_mid_press(self):
        # Task stopped while the middle button was held: release the button,
        # let the stop signal propagate, and do not fall back to a second click.
        task = Mock()
        task.sleep.side_effect = SystemExit(0)
        with self.assertRaises(SystemExit):
            self.ci.middle_click_in_place(task, down_time=0.2)
        task.mouse_down.assert_called_once_with(key='middle')
        task.mouse_up.assert_called_once_with(key='middle')
        task.click.assert_not_called()

    def test_releases_middle_and_propagates_exception(self):
        task = Mock()
        task.sleep.side_effect = RuntimeError('task stopped')
        with self.assertRaises(RuntimeError):
            self.ci.middle_click_in_place(task, down_time=0.2)
        task.mouse_down.assert_called_once_with(key='middle')
        task.mouse_up.assert_called_once_with(key='middle')
        task.click.assert_not_called()


if __name__ == '__main__':
    unittest.main()
