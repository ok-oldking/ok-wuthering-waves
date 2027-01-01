import unittest
from contextlib import chdir
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock

from src.task.EnhanceEchoTask import EnhanceEchoTask


class TestEnhanceEchoScreenshots(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(TemporaryDirectory())
        self.enterContext(chdir(folder))
        self.history = []
        for name in ("error", "success", "failed"):
            previous = Path("screenshots") / name / "previous.png"
            previous.parent.mkdir(parents=True)
            previous.write_bytes(b"previous screenshot")
            self.history.append(previous)

        self.task = EnhanceEchoTask(Mock(debug=False), None)
        self.task.tr = str
        self.task.log_info = Mock()

    def assert_history_preserved(self):
        for previous in self.history:
            self.assertTrue(previous.is_file(), f"{previous} was deleted")
            self.assertEqual(previous.read_bytes(), b"previous screenshot")

    def test_wrong_screen_keeps_screenshot_history(self):
        self.task.find_echo_enhance = Mock(return_value=None)

        with self.assertRaisesRegex(Exception, "Start after filtering"):
            self.task.run()

        self.assert_history_preserved()

    def test_no_level_zero_echo_keeps_screenshot_history(self):
        self.task.find_echo_enhance = Mock(return_value=True)
        self.task.select_0_level_echo = Mock(return_value=False)

        self.task.run()

        self.assert_history_preserved()


if __name__ == "__main__":
    unittest.main()
