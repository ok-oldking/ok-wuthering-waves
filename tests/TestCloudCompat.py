# -*- coding: utf-8 -*-
"""Regression tests for the opt-in cloud compatibility mode.

Covers:
  1. default-off behaviour, resolution mapping/writeback and browser-only
     contract relaxation;
  2. BackBrake sliding-window limit and single warning;
  3. BaseWWTask.ensure_main / is_main throttle cloud ESC to a small budget
     (never disable it outright -- upstream has no recovery fallback);
  4. config.py registers the Cloud Game option and keeps the upstream default.

With the mode off, behaviour must be identical to before this patch.
"""
import importlib.util
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
# Self-contained: prefer an explicit working dir (local green package), then a
# local working dir if it exists, otherwise fall back to the repo root so CI
# (which has no local ok-ww install) can import this test without chdir failing.
_WORK = os.environ.get('OKWW_WORK')
if not _WORK:
    _local_work = Path(r'C:/Users/Jn/AppData/Local/ok-ww/data/apps/ok-ww/working')
    _WORK = str(_local_work) if _local_work.is_dir() else str(ROOT)
WORK = _WORK
os.chdir(WORK)
sys.path.insert(0, str(WORK))
sys.path.insert(0, str(ROOT))


def load_from_repo(relative, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / relative)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


cc = load_from_repo('src/cloud_compat.py', '_cloud_compat_upstream_test')
# BaseWWTask imports cloud_compat lazily from the src package. Point that name
# at this branch's module so the test is self-contained before restore/deploy.
import src as _src_pkg
_src_pkg.cloud_compat = cc
sys.modules['src.cloud_compat'] = cc
bwt = load_from_repo('src/task/BaseWWTask.py', '_base_ww_task_compat_upstream_test')


class FakeOption:
    def __init__(self, values):
        self._values = values

    def get(self, key, default=None):
        return self._values.get(key, default)


class FakeGlobal:
    def __init__(self, values):
        self._option = FakeOption(values)

    def get_config(self, name):
        return self._option


class CloudCompatSettingsTest(unittest.TestCase):

    def test_default_off_when_no_config(self):
        with patch.object(cc.og, 'global_config', None, create=True):
            self.assertFalse(cc.compat_enabled())
            self.assertIsNone(cc.selected_resolution())

    def test_compat_enabled_flag(self):
        with patch.object(cc.og, 'global_config', FakeGlobal({cc.COMPAT_ENABLE_KEY: True}), create=True):
            self.assertTrue(cc.compat_enabled())
        with patch.object(cc.og, 'global_config', FakeGlobal({cc.COMPAT_ENABLE_KEY: False}), create=True):
            self.assertFalse(cc.compat_enabled())

    def test_resolution_mapping(self):
        self.assertIsNone(cc.RES_DEFAULT)
        self.assertIsNone(cc.RESOLUTIONS['Keep upstream default'])
        self.assertEqual(cc.RESOLUTIONS['1600x900'], (1600, 900))
        self.assertEqual(cc.RESOLUTIONS['1920x1080'], (1920, 1080))
        self.assertEqual(cc.RESOLUTIONS['1280x720'], (1280, 720))
        with patch.object(cc.og, 'global_config',
                          FakeGlobal({cc.RESOLUTION_KEY: '1920x1080'}), create=True):
            self.assertEqual(cc.selected_resolution(), (1920, 1080))
        with patch.object(cc.og, 'global_config',
                          FakeGlobal({cc.RESOLUTION_KEY: 'garbage'}), create=True):
            self.assertIsNone(cc.selected_resolution())
        with patch.object(cc.og, 'global_config',
                          FakeGlobal({cc.RESOLUTION_KEY: 'Keep upstream default'}), create=True):
            self.assertIsNone(cc.selected_resolution())

    def test_apply_resolution_writes_browser_config(self):
        browser = {'resolution': (1280, 720)}
        config = {'browser': browser}
        with patch.object(cc.og, 'global_config',
                          FakeGlobal({cc.RESOLUTION_KEY: '1920x1080'}), create=True), \
             patch.object(cc.og, 'config', config, create=True):
            result = cc.apply_resolution()
        self.assertEqual(result, (1920, 1080))
        self.assertEqual(browser['resolution'], (1920, 1080))

    def test_apply_resolution_noop_when_unset(self):
        browser = {'resolution': (1280, 720)}
        config = {'browser': browser}
        with patch.object(cc.og, 'global_config', FakeGlobal({}), create=True), \
             patch.object(cc.og, 'config', config, create=True):
            result = cc.apply_resolution()
        self.assertIsNone(result)
        self.assertEqual(browser['resolution'], (1280, 720))

    def test_relax_resolution_only_on_browser_device(self):
        config = {'supported_resolution': {'ratio': '16:9', 'min_size': (1280, 720)}}
        browser_dm = SimpleNamespace(get_preferred_device=lambda: {'device': 'browser'})
        pc_dm = SimpleNamespace(get_preferred_device=lambda: {'device': 'windows'})

        # compat off: never relax
        with patch.object(cc.og, 'global_config', FakeGlobal({}), create=True), \
             patch.object(cc.og, 'config', config, create=True):
            self.assertFalse(cc.relax_resolution(browser_dm))
        self.assertEqual(config['supported_resolution']['ratio'], '16:9')

        # compat on but PC device: still never relax (review point 3)
        with patch.object(cc.og, 'global_config',
                          FakeGlobal({cc.COMPAT_ENABLE_KEY: True}), create=True), \
             patch.object(cc.og, 'config', config, create=True):
            self.assertFalse(cc.relax_resolution(pc_dm))
        self.assertEqual(config['supported_resolution']['ratio'], '16:9')

        # compat on + browser device: relax
        with patch.object(cc.og, 'global_config',
                          FakeGlobal({cc.COMPAT_ENABLE_KEY: True}), create=True), \
             patch.object(cc.og, 'config', config, create=True):
            self.assertTrue(cc.relax_resolution(browser_dm))
        self.assertIsNone(config['supported_resolution']['ratio'])
        self.assertIsNone(config['supported_resolution']['min_size'])

    def test_config_defaults_and_registration(self):
        text = (ROOT / 'config.py').read_text(encoding='utf-8')
        self.assertIn("'resolution': (1920, 1080)", text)
        self.assertNotIn("'resolution': (1600, 900)", text)
        self.assertIn("cloud_config_option", text)
        self.assertIn("'Compat Mode': False", text)
        self.assertIn("'Keep upstream default'", text)


class BackBrakeTest(unittest.TestCase):

    def test_allows_up_to_limit_then_blocks(self):
        brake = cc.BackBrake()
        warned = []

        def warn():
            warned.append(1)

        for _ in range(cc.BACK_STORM_LIMIT):
            self.assertTrue(brake.allow(warn=warn))
        self.assertFalse(brake.allow(warn=warn))
        self.assertFalse(brake.allow(warn=warn))
        self.assertEqual(len(warned), 1)

    def test_reset_clears_state(self):
        brake = cc.BackBrake()
        for _ in range(cc.BACK_STORM_LIMIT):
            brake.allow()
        self.assertFalse(brake.allow())
        brake.reset()
        self.assertTrue(brake.allow())


class EnsureMainEscTest(unittest.TestCase):

    def setUp(self):
        app_patch = patch.object(bwt.og, 'my_app',
                                 SimpleNamespace(logged_in=False), create=True)
        app_patch.start()
        self.addCleanup(app_patch.stop)

    def make_task(self):
        task = bwt.BaseWWTask.__new__(bwt.BaseWWTask)
        task.is_browser = lambda: True
        task.info_set = Mock()
        task.logged_in = True
        task.wait_until = Mock(return_value=True)
        task.sleep = Mock()
        task.is_main = Mock(return_value=True)
        return task

    def test_ensure_main_keeps_esc_and_arms_budget_in_compat_mode(self):
        task = self.make_task()
        task.wait_until = lambda predicate, **kwargs: predicate()
        with patch.object(cc.og, 'global_config',
                          FakeGlobal({cc.COMPAT_ENABLE_KEY: True}), create=True):
            task.ensure_main(esc=True, time_out=1)
        # ESC stays enabled (upstream has no recovery fallback); a per-run
        # budget is armed instead of disabling ESC.
        self.assertTrue(task.is_main.call_args[1]['esc'])
        self.assertEqual(task._cloud_esc_used, 0)

    def test_ensure_main_keeps_esc_when_off(self):
        task = self.make_task()
        task.wait_until = lambda predicate, **kwargs: predicate()
        with patch.object(cc.og, 'global_config', FakeGlobal({}), create=True):
            task.ensure_main(esc=True, time_out=1)
        self.assertTrue(task.is_main.call_args[1]['esc'])

    def make_real_is_main_task(self, compat):
        task = bwt.BaseWWTask.__new__(bwt.BaseWWTask)
        task.is_browser = lambda: True
        task.in_team_and_world = Mock(return_value=False)
        task.wait_login = Mock(return_value=False)
        task.login_screen_visible = False
        task.handle_monthly_card = Mock(return_value=False)
        task.handle_cloud_disconnect = Mock(return_value=False)
        task.back = Mock()
        task.log_debug = Mock()
        task.log_warning = Mock()
        task.tr = lambda text: text
        self.cfg_patch = patch.object(cc.og, 'global_config',
                                      FakeGlobal({cc.COMPAT_ENABLE_KEY: compat}),
                                      create=True)
        self.cfg_patch.start()
        self.addCleanup(self.cfg_patch.stop)
        return task

    def test_is_main_throttles_esc_in_compat_mode(self):
        task = self.make_real_is_main_task(compat=True)
        # Compat mode allows a small ESC budget so a genuine menu/dialog can
        # still be dismissed, then stops -- it never disables ESC outright.
        for _ in range(cc.ESC_GRACE):
            self.assertFalse(task.is_main(esc=True))
        self.assertEqual(task.back.call_count, cc.ESC_GRACE)
        # Every press after the budget is spent does nothing.
        for _ in range(5):
            self.assertFalse(task.is_main(esc=True))
        self.assertEqual(task.back.call_count, cc.ESC_GRACE)

    def make_back_task(self, compat):
        task = bwt.BaseWWTask.__new__(bwt.BaseWWTask)
        task.is_browser = lambda: True
        task.log_warning = Mock()
        task.tr = lambda text: text
        patcher = patch.object(cc.og, 'global_config',
                               FakeGlobal({cc.COMPAT_ENABLE_KEY: compat}), create=True)
        patcher.start()
        self.addCleanup(patcher.stop)
        return task

    def test_back_brakes_after_limit(self):
        task = self.make_back_task(compat=True)
        parent = bwt.BaseWWTask.__mro__[1]
        with patch.object(parent, 'back', Mock(), create=True) as parent_back:
            for _ in range(cc.BACK_STORM_LIMIT + 2):
                task.back(after_sleep=0)
        self.assertEqual(parent_back.call_count, cc.BACK_STORM_LIMIT)
        task.log_warning.assert_called_once()

    def test_back_keeps_calling_parent_when_off(self):
        task = self.make_back_task(compat=False)
        parent = bwt.BaseWWTask.__mro__[1]
        with patch.object(parent, 'back', Mock(), create=True) as parent_back:
            for _ in range(cc.BACK_STORM_LIMIT + 2):
                task.back(after_sleep=0)
        self.assertEqual(parent_back.call_count, cc.BACK_STORM_LIMIT + 2)
        task.log_warning.assert_not_called()

    def test_is_main_keeps_esc_when_off(self):
        task = self.make_real_is_main_task(compat=False)
        for _ in range(cc.BACK_STORM_LIMIT + 2):
            self.assertFalse(task.is_main(esc=True))
        self.assertEqual(task.back.call_count, cc.BACK_STORM_LIMIT + 2)
        task.log_warning.assert_not_called()


if __name__ == '__main__':
    unittest.main()
