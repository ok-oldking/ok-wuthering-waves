import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtWidgets import QApplication, QPushButton, QWidget

from src.gui.MultiAccountConfigDialog import MultiAccountConfigDialog
from src.gui.MultiAccountConfigTab import MultiAccountConfigTab

SAVE_LABELS = ('保存配置', 'Save and Close')


class FakeTask:
    running = False
    enabled = False
    start_time = 0
    name = 'MultiAccountDailyTask'
    info = {}

    def __init__(self, config_folder):
        self.executor = SimpleNamespace(config_folder=config_folder)

    def tr(self, text):
        return text


class TestMultiAccountDialogSingleSave(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def dialog(self, config_folder):
        parent = QWidget()
        parent.resize(1200, 800)
        dialog = MultiAccountConfigDialog(parent, FakeTask(config_folder))
        dialog.show()
        self.addCleanup(dialog.deleteLater)
        self.addCleanup(parent.deleteLater)
        return dialog

    def visible_save_buttons(self, dialog):
        return [button.text() for button in dialog.findChildren(QPushButton)
                if button.isVisibleTo(dialog) and button.text() in SAVE_LABELS]

    def test_dialog_shows_only_the_footer_save_button(self):
        with tempfile.TemporaryDirectory() as folder:
            dialog = self.dialog(folder)
            self.assertEqual(['Save and Close'], self.visible_save_buttons(dialog))
            self.assertTrue(dialog.editor.save_button.isHidden())

    def test_standalone_tab_keeps_its_save_button(self):
        tab = MultiAccountConfigTab()
        self.addCleanup(tab.deleteLater)
        self.assertFalse(tab.save_button.isHidden())

    def test_validate_still_saves_through_the_dialog(self):
        with tempfile.TemporaryDirectory() as folder:
            dialog = self.dialog(folder)
            with patch.object(dialog.editor, 'save_accounts', return_value=True) as save:
                self.assertTrue(dialog.validate())
            save.assert_called_once_with(notify=False)


if __name__ == '__main__':
    unittest.main()
