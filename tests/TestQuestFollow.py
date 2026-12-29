import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np

from ok import Box
from src.task.quest_escort import FollowTrack
from src.task.quest_follow import FOLLOW_OBJECTIVE_RE, follow_marker


class TestQuestFollow(unittest.TestCase):
    def test_companions(self):
        for text in ('和莉莉一起前往演奏的舞台', '與莉莉一同前往', '跟随白猫', 'Head to the stage with Lily',
                     'リリーと一緒に行く', '릴리와 함께 이동', 'Sigue a Lily'):
            self.assertRegex(text, FOLLOW_OBJECTIVE_RE)
        self.assertNotRegex('前往大厅车厢', FOLLOW_OBJECTIVE_RE)

    def test_star_beats_golden_lamps_and_broken_ring(self):
        frame = np.zeros((1080, 1920, 3), np.uint8)
        gold = (161, 238, 249)
        cv2.circle(frame, (1662, 286), 30, gold, -1)
        cv2.circle(frame, (1662, 286), 7, (255, 255, 255), -1)
        cv2.circle(frame, (459, 674), 4, (255, 255, 255), -1)
        cv2.ellipse(frame, (459, 674), (14, 14), 0, 0, 235, gold, 2)
        self.assertIsNone(follow_marker(frame))
        cv2.circle(frame, (459, 674), 14, gold, 2)
        self.assertEqual(follow_marker(frame).center(), (459, 674))

    def test_wait_close_reacquire_stop_on_loss_or_retreat(self):
        track = FollowTrack()
        star = Box(440, 660, 30, 30)
        def direction(d, marker=star):
            return track.direction(marker, 1920, 1080, d)
        self.assertIsNone(direction(3))
        self.assertIsNone(direction(4))
        self.assertEqual(direction(6), 'a')
        self.assertIsNone(direction(6, None))
        self.assertEqual(direction(7), 'a')
        self.assertIsNone(direction(8))
        self.assertIsNone(direction(8))
        self.assertEqual(direction(8, Box(945, 400, 30, 30)), 'w')

    def test_walk_forward_after_lily_sets_off(self):
        track = FollowTrack()
        self.assertIsNone(track.direction(Box(440, 660, 30, 30), 1920, 1080, 2))
        for x, y, d in [(676, 363, 5), (801, 339, 8), (820, 350, 7)]:
            self.assertEqual(track.direction(Box(x-14, y-14, 28, 28), 1920, 1080, d), 'w')

    @patch('src.task.quest_escort.follow_marker', return_value=Box(440, 660, 30, 30))
    def test_close_wait_does_not_detour_but_wall_yields(self, _):
        task = Mock(_last_progress_time=1)
        task.width_of_screen.side_effect = lambda x: 1920*x
        task.height_of_screen.side_effect = lambda y: 1080*y
        track = FollowTrack()
        track.advance(task, 30, 3, 20)
        task._stop_all_movement.assert_called_once()
        task._wait_for_player.assert_not_called()
        track.advance(task, 31, 8, 20)
        task.send_key.assert_called_once()
        task.middle_click.assert_called_once()
        track.advance(task, 52, 8, 20)
        task._wait_for_player.assert_called_once_with('stalled', 8)
