import unittest
from unittest.mock import Mock, patch

import numpy as np
from ok import Box

from src.task.quest_diary import close_story_diary
from tests.TestQuestHandover import Quest


class TestQuestDiary(unittest.TestCase):
    def setUp(self):
        self.idle = self.enterContext(patch('src.task.quest_diary.player_idle', return_value=True))
        q = self.q = Quest()
        q._wait_for_player('screen')
        q.config = {}
        q.frame = np.zeros((540, 960, 3), np.uint8)
        q.box_of_screen = Mock()
        q.find_one.return_value = Box(908, 80, 20, 20)
        q.ocr = Mock(return_value=[Box(470, 110, 20, 16, name='日记')])
        q.click_box = Mock(side_effect=lambda *a, **k: q.events.append('close') or True)

    def test_idle_frames_before_click_then_notify(self):
        q = self.q
        self.idle.return_value = False
        self.assertFalse(close_story_diary(q))
        self.idle.return_value = True
        for _ in range(2):
            self.assertTrue(close_story_diary(q))
        q.click_box.assert_not_called()
        self.assertTrue(close_story_diary(q))
        self.assertEqual(q.events[2:], ['close', 'Automatic control restored. Main quest continues.'])

    def test_no_title_no_close_and_failed_click_no_recovery(self):
        q = self.q
        q.ocr.return_value[0].name = '编队'
        self.assertFalse(close_story_diary(q))
        q.click_box.assert_not_called()
        q.ocr.return_value[0].name = 'Diary'
        q.click_box.side_effect = None
        q.click_box.return_value = False
        for _ in range(3):
            close_story_diary(q)
        q.click_box.assert_called_once()
        self.assertIsNotNone(q._manual_wait)
        q.notification.assert_called_once()

    def test_left_button_prompt_releases_on_stop_and_does_not_repeat(self):
        q = self.q
        q.find_one.return_value = None
        q.ocr.return_value[0].name = '请长按'
        q.mouse_down = Mock(side_effect=lambda: q.events.append('down'))
        q.mouse_up = Mock(side_effect=lambda: q.events.append('up'))
        self.assertFalse(close_story_diary(q))
        q.frame[435, 360] = (56, 225, 255)
        q.frame[435, 365] = q.frame[442, 363] = 255
        for _ in range(2):
            close_story_diary(q)
        q.mouse_down.assert_not_called()
        q.executor.sleep.side_effect = lambda t: setattr(q, 'paused', True)
        close_story_diary(q)
        self.assertEqual(q.events[2:], ['down', 'Automatic control restored. Main quest continues.', 'up'])
        q.paused = False
        self.assertFalse(close_story_diary(q))
        q.mouse_down.assert_called_once()
