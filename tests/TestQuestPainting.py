import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import numpy as np

from src.task.quest_playback import observe_playback
from tests.TestQuestHandover import Quest


def line(name, x=0):
    return SimpleNamespace(name=name, center=lambda: (x, 54))


class TestQuestPainting(unittest.TestCase):
    def setUp(self):
        self.idle = self.enterContext(patch('src.task.quest_playback.player_idle', return_value=True))
        q = self.q = Quest()
        q._last_objective = '继续查看挂画'
        q.config = {}
        q.box_of_screen = lambda x, *args: x
        self.controls = [line('Q', 1587), line('快进', 1672)]
        self.caption = [line('赫利曼'), line('我的孩子们')]
        q.ocr = Mock(side_effect=lambda box, log: self.controls if box > .7 else self.caption)
        self.now = 100

    def frames(self, count):
        for _ in range(count):
            self.now += 1
            observe_playback(self.q, self.now)

    def test_keycap_with_caption_when_ocr_omits_q(self):
        q = self.q
        q._last_objective = '继续向前'
        q.frame = np.zeros((1080, 1920, 3), np.uint8)
        self.controls.pop(0)
        self.frames(4)
        q.frame[42:66, 1574:1598] = 255
        self.frames(4)
        self.assertEqual(q.events, [])
        q.frame[48:60, 1580:1592] = 40
        self.frames(5)
        self.caption[-1] = line('下一行')
        self.frames(4)
        self.assertEqual(q.events, ['q'])

    @patch('src.task.quest_playback.continue_prompt', return_value=True)
    def test_page_yields_to_skip_and_advances_once_per_line(self, prompt):
        q = self.q
        q.find_skip = Mock(return_value=object())
        q._wait_for_player('screen')
        self.frames(4)
        self.assertEqual(len(q.events), 2)
        q.find_skip.return_value = None
        self.frames(6)
        self.caption[-1] = line('下一页')
        self.frames(5)
        self.assertEqual(q.events[2:], ['space', 'Automatic control restored. Main quest continues.', 'space'])

    def test_wait_for_idle_then_take_over_once_on_key(self):
        q = self.q
        q._wait_for_player('screen')
        self.frames(2)
        self.idle.return_value = False
        self.frames(2)
        self.idle.return_value = True
        self.frames(2)
        self.assertIsNotNone(q._manual_wait)
        self.frames(6)
        self.assertIsNone(q._manual_wait)
        self.assertEqual(q.events[2:], ['q', 'Automatic control restored. Main quest continues.'])

    def test_failed_input_stays_passive(self):
        q = self.q
        q.sent = False
        q._wait_for_player('screen')
        self.frames(8)
        self.assertEqual(q.events[2:], ['q'])
        self.assertIsNotNone(q._manual_wait)
        self.assertFalse(q._taking_control)

    def test_caption_change_tracks_progress_even_without_skip(self):
        self.q.config['Skip Dialog'] = False
        self.frames(33)
        self.assertEqual(self.q._non_world_last_change, 101)
        self.caption[-1] = line('你要继续治疗他们')
        self.frames(1)
        self.assertEqual(self.q._non_world_last_change, self.now)
        self.assertEqual(self.q.events, [])

    def test_active_playback_does_not_notify_or_toggle_twice(self):
        self.frames(8)
        self.assertEqual(self.q.events, ['q'])

    def test_pause_stop_and_missing_evidence(self):
        q = self.q
        q.paused = True
        self.frames(4)
        q.paused = q.enabled = False
        self.frames(4)
        q.enabled = True
        q._last_objective = '跟随奇异的猫'
        self.frames(4)
        q.ocr.assert_not_called()
        q._last_objective = '查看挂画'
        self.caption.clear()
        self.frames(4)
        self.controls.pop()
        self.caption.append(line('赫利曼'))
        self.frames(4)
        self.assertEqual(q.events, [])
