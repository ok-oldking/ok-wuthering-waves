import json
import os
import signal
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication

from ok import Config
from src.gui import MacForegroundTab as tab_module
from src.macos_entry import default_action
from src.macos_gui import gui_config


class TestMacWindow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.addCleanup(os.chdir, os.getcwd())
        self.addCleanup(setattr, Config, 'config_folder', Config.config_folder)
        os.chdir(self.folder)
        Config.config_folder = str(self.folder / 'configs')

    def tab(self, granted=True):
        state = SimpleNamespace(kind=SimpleNamespace(value='accessibility'), granted=granted)
        service = Mock()
        service.snapshot.return_value = (state,)
        with patch('ok.device.services.permissions.create_permission_service', return_value=service):
            tab = tab_module.MacForegroundTab()
        tab.timer.stop()
        self.addCleanup(tab.deleteLater)
        return tab

    def wait(self, done):
        end = time.monotonic() + 20
        while not done():
            self.assertLess(time.monotonic(), end)
            self.app.processEvents()
            time.sleep(.01)

    def test_opening_the_package_never_starts_the_game(self):
        for packaged, action in ((True, 'gui'), (False, 'enter')):
            with patch('pyappify.is_package_install', return_value=packaged):
                self.assertEqual(default_action(), action)

    def test_window_has_no_unguarded_tasks_or_game_capture(self):
        config = gui_config()
        self.assertEqual(config['onetime_tasks'] + config['trigger_tasks'], [])
        self.assertFalse(config['custom_tasks'] or config['check_mutex'])
        for key in ('macos', 'windows', 'browser', 'adb', 'child_session', 'update_pyappify', 'mcp'):
            self.assertNotIn(key, config)
        self.assertNotIn('Cloud Game', [option.name for option in config['global_configs']])

    def test_command_waits_for_idle_input_and_runs_alone(self):
        tab = self.tab()
        with patch.object(tab, 'launch') as launch, patch.object(tab_module, 'idle_seconds', return_value=5.9):
            tab.request('status')
            tab.tick()
            launch.assert_not_called()
            tab.request('daily')
            self.assertEqual(tab.pending, 'status')
            self.assertFalse(tab.buttons['daily'].isEnabled())
            tab_module.idle_seconds.return_value = 6.1
            tab.tick()
            launch.assert_called_once_with('status')

    def test_waiting_command_can_be_cancelled(self):
        tab = self.tab()
        tab.request('daily')
        tab.stop()
        with patch.object(tab, 'launch') as launch, patch.object(tab_module, 'idle_seconds', return_value=60):
            tab.tick()
            launch.assert_not_called()
        self.assertTrue(tab.buttons['daily'].isEnabled())

    def test_output_and_result_of_a_command(self):
        Path('main.py').write_text("import sys; print('ran', sys.argv[1]); sys.exit(sys.argv[1] != 'status')")
        for action, ok in (('status', True), ('enter', False)):
            tab = self.tab()
            tab.launch(action)
            self.assertFalse(tab.buttons[action].isEnabled())
            self.wait(lambda: tab.process is None)
            self.assertIn('ran ' + action, tab.output.toPlainText())
            self.assertEqual(tab.status.text(), tab_module.text('done' if ok else 'failed') + tab_module.text(action))

    @unittest.skipIf(sys.platform == 'win32', 'Windows cannot interrupt one process')
    def test_stop_lets_the_command_release_input(self):
        Path('main.py').write_text("import time\ntry:\n  print('up', flush=True); time.sleep(30)\n"
                                   "finally:\n  open('released', 'w').close()")
        tab = self.tab()
        tab.launch('enter')
        self.wait(lambda: 'up' in tab.output.toPlainText())
        with patch.object(tab_module.os, 'kill', side_effect=os.kill) as kill:
            tab.stop()
            tab.stop()
        kill.assert_called_once()
        self.assertEqual(kill.call_args.args[1], signal.SIGINT)
        self.wait(lambda: tab.process is None)
        self.assertTrue(Path('released').exists())

    def test_cultivation_choice_is_what_the_task_loads(self):
        defaults = {tab_module.FARM: 'Tacet Suppression', 'Other': 1}
        self.assertFalse(tab_module.cultivation_selected())
        tab_module.select_cultivation()
        self.assertTrue(tab_module.cultivation_selected())
        self.assertEqual(dict(Config('DailyTask', defaults)), {**defaults, tab_module.FARM: tab_module.CULTIVATION})
        path = tab_module.daily_config()
        path.write_text(json.dumps({tab_module.FARM: 'Forgery Challenge', 'Other': 7}), encoding='utf-8')
        tab_module.select_cultivation()
        self.assertEqual(Config('DailyTask', defaults)['Other'], 7)

    def test_permissions_are_only_requested_on_click(self):
        tab = self.tab(granted=False)
        tab.refresh()
        tab.permissions.request.assert_not_called()
        self.assertFalse(tab.permission_button.isHidden())
        tab.permission_button.click()
        tab.permissions.request.assert_called_once()


if __name__ == '__main__':
    unittest.main()
