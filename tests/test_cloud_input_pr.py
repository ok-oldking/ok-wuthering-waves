"""Cloud mouse input does not move the pointer or swallow cancellation."""
import unittest
from unittest.mock import Mock, patch

from ok import og
from src import cloud_input
from src.task.BaseWWTask import BaseWWTask


class MiddleClickTest(unittest.TestCase):
    def setUp(self):
        self.ci = cloud_input
        self.settings = {}
        config = self.enterContext(patch.object(og, 'global_config'))
        config.get_config.return_value = self.settings

    def _configure(self, settings):
        self.settings.update(settings)

    def test_center_camera_preserves_local_and_disabled_clicks(self):
        for browser, enabled in [(False, True), (True, False)]:
            task = Mock()
            task.is_browser.return_value = browser
            self.settings[self.ci.KEY_MIDDLE_NO_MOVE] = enabled
            BaseWWTask.center_camera(task)
            task.click.assert_called_once_with(0.5, 0.5, down_time=0.2, key='middle')
            task.mouse_down.assert_not_called()

    def test_center_camera_stop_does_not_fall_back(self):
        task = Mock()
        task.is_browser.return_value = True
        task.sleep.side_effect = SystemExit()
        with self.assertRaises(SystemExit):
            BaseWWTask.center_camera(task)
        task.mouse_up.assert_called_once_with(key='middle')
        task.click.assert_not_called()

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
