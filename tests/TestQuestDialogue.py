import unittest
from unittest.mock import patch

import cv2

from ok import Box
from src.task.quest_bright_skip import bright_icon, bright_story_skip
from src.task.quest_dialogue import letterbox_choice_skip
from tests.TestQuestStory import StoryQuest


class ChoiceQuest(StoryQuest):
    def _story_skip(self):
        return super()._story_skip() or letterbox_choice_skip(self)


class TestQuestDialogue(unittest.TestCase):
    def setUp(self):
        self.idle = self.enterContext(patch('src.task.quest_story.player_idle', return_value=True))
        q = self.q = ChoiceQuest()
        q.frame[:60] = q.frame[-60:] = 0
        q.find_one.side_effect = None
        q.find_one.return_value = None

    def toolbar(self):
        for x in (842, 878, 915):
            cv2.circle(self.q.frame, (x, 94), 8, (255, 255, 255), 2)

    def test_bright_sky_requires_toolbar_bars_and_skip_glyph(self):
        q = self.q
        skip = Box(28, 84, 20, 20, name='skip_dialog_new')
        q.find_one.return_value = skip
        self.assertIsNone(bright_story_skip(q))
        self.toolbar()
        self.assertIs(bright_story_skip(q), skip)
        q.find_one.assert_called_with('skip_dialog_new', threshold=.80, frame_processor=bright_icon)
        q.frame[:60] = 234
        self.assertIsNone(bright_story_skip(q))
        q.frame[:60] = 0
        q.find_one.return_value = None
        self.assertIsNone(bright_story_skip(q))

    def test_bright_mask_separates_icon_from_pale_sky(self):
        patch = self.q.frame[:20, :20].copy()
        patch[:] = (232, 241, 238)
        patch[5:15, 5:15] = 253
        self.assertEqual((bright_icon(patch)[:, :, 0] > 0).sum(), 100)

    def test_letterbox_without_subtitles_waits_for_idle_and_clicks_once(self):
        self.toolbar()
        q = self.q
        self.idle.return_value = False
        q.observe(4)
        self.idle.return_value = True
        q.observe(2)
        q.click_box.assert_not_called()
        q.observe(1)
        q.click_box.assert_called_once()
        self.assertEqual(q.events[-2:], ['click', 'Automatic control restored. Main quest continues.'])
        self.assertEqual(q.notification.call_count, 2)

    def test_reply_must_have_prompt_bubble_and_text(self):
        q = self.q
        icons = {'pick_up_f_hcenter_vcenter': Box(670, 323, 12, 12)}
        q.find_one.side_effect = lambda name, **kw: icons.get(name)
        q.observe(3)
        icons['dialog_3_dots'] = Box(704, 324, 12, 10)
        q.observe(3)
        q.click_box.assert_not_called()
        q.ocr.side_effect = lambda box, **kw: [Box(740, 325, 50, 12, name='Reply')] if box == 'reply' else []
        q.box_of_screen.side_effect = lambda x, *args: 'reply' if .69 < x < .76 else None
        q.observe(3)
        q.click_box.assert_called_once()

    def test_blocked_or_failed_takeover_never_notifies(self):
        self.toolbar()
        q = self.q
        q._skip_at_entry = True
        q.observe(3)
        q._skip_at_entry = False
        q.config['Skip Dialog'] = False
        q.observe(3)
        q.config['Skip Dialog'] = True
        q.paused = True
        q.observe(3)
        q.paused, q.enabled = False, False
        q.observe(3)
        q.click_box.assert_not_called()
        q.enabled = True
        q.click_box.side_effect = None
        q.click_box.return_value = False
        q.observe(3)
        q.click_box.assert_called_once()
        q.notification.assert_called_once()
        q.wait_until.assert_not_called()

    def test_unrelated_bright_background_or_missing_skip_is_ignored(self):
        q = self.q
        q.frame[75:110, 820:940] = 255
        q.observe(4)
        q.frame[75:110, 820:940] = 90
        self.toolbar()
        q.find_skip.return_value = None
        q.observe(4)
        q.click_box.assert_not_called()
