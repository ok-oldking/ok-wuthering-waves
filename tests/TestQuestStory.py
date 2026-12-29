import unittest
from unittest.mock import Mock, patch

import numpy as np

from ok import Box
from src.task.SkipBaseTask import SkipBaseTask
from src.task.quest_story import StoryHandover
from src.task.quest_trial import has_mapless_quest_hud
from tests.TestQuestHandover import Quest


class StoryQuest(StoryHandover, Quest):
    check_skip = SkipBaseTask.check_skip

    def __init__(self):
        super().__init__()
        self.config = {'Skip Dialog': True}
        self.frame = np.full((540, 960, 3), 100, np.uint8)
        self.width_of_screen = lambda ratio: round(960 * ratio)
        self.height_of_screen = lambda ratio: round(540 * ratio)
        self.box_of_screen = Mock()
        self.in_playable_world.return_value = False
        self.find_skip = Mock(return_value=None)
        self._wait_for_player('screen')
        self.find_skip.return_value = Box(30, 85, 18, 18, name='skip_dialog_new')
        self.find_one.side_effect = lambda name, **kw: name == 'btn_dialog_eye'
        self.click_box = Mock(side_effect=lambda *a, **kw: self.events.append('click') or True)
        self.wait_until = Mock(return_value=True)
        self.sleep = Mock()
        self.ocr = Mock(return_value=[])


class TestQuestStory(unittest.TestCase):
    def test_reduced_train_hud_requires_skills_and_tracked_destination(self):
        q = self.q
        q.find_one.side_effect = lambda name, **kw: name in ('e', 'r', 'q')
        q.read_quest_hud.return_value = ('继续向前', 13, None)
        self.assertTrue(has_mapless_quest_hud(q))
        q.find_one.side_effect = lambda name, **kw: name == 'e'
        self.assertFalse(has_mapless_quest_hud(q))
        q.find_one.side_effect = lambda *a, **kw: True
        q.read_quest_hud.return_value = ('继续向前', None, None)
        self.assertFalse(has_mapless_quest_hud(q))
        q.read_quest_hud.return_value = ('继续向前', 13, None)
        q.is_main_quest_tracked.return_value = False
        self.assertFalse(has_mapless_quest_hud(q))

    def setUp(self):
        self.idle = self.enterContext(patch('src.task.quest_story.player_idle', return_value=True))
        self.q = StoryQuest()

    def test_story_without_world_hud_resumes_after_click(self):
        q = self.q
        self.idle.return_value = False
        q.observe(4)
        self.idle.return_value = True
        q.observe(2)
        q.click_box.assert_not_called()
        q.notification.assert_called_once()
        q.observe(1)
        q.click_box.assert_called_once()
        q.wait_until.assert_called_once_with(q.skip_confirm, time_out=3, raise_if_not_found=False)
        self.assertEqual(q.events[-2:], ['click', 'Automatic control restored. Main quest continues.'])
        q.read_quest_hud.assert_not_called()
        q._navigate_to_quest_objective.assert_not_called()

    def test_isolated_icon_unrelated_ui_or_disabled_skipping(self):
        q = self.q
        q.observe(1)
        q.find_one.side_effect = None
        q.find_one.return_value = None
        q.observe(4)
        q.config['Skip Dialog'] = False
        q.find_one.return_value = True
        q.observe(4)
        q.click_box.assert_not_called()
        q.notification.assert_called_once()

    def test_letterboxed_subtitles_require_skip_button(self):
        q = self.q
        q.find_one.side_effect = None
        q.find_one.return_value = None
        q.frame[:60] = q.frame[-60:] = 0
        q.ocr.return_value = [Box(345, 400, 120, 15, name='莉莉姐姐，你要下车了吗？')]
        skip = q.find_skip.return_value
        q.find_skip.return_value = None
        q.observe(3)
        q.click_box.assert_not_called()
        q.find_skip.return_value = skip
        q.observe(3)
        self.assertEqual(q.notification.call_count, 2)

    def test_player_activity_or_pause_cancels_candidate(self):
        q = self.q
        q.observe(2)
        self.idle.return_value = False
        q.observe(1)
        self.idle.return_value = True
        q.observe(2)
        q.paused = True
        q.observe(4)
        q.paused = False
        q.enabled = False
        q.observe(3)
        q.click_box.assert_not_called()
        q.notification.assert_called_once()

    def test_failed_click_does_not_confirm_or_notify(self):
        q = self.q
        q.click_box.side_effect = None
        q.click_box.return_value = False
        q.observe(3)
        q.click_box.assert_called_once()
        q.wait_until.assert_not_called()
        q.notification.assert_called_once()
        self.assertIsNotNone(q._manual_wait)
