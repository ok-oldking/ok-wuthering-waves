import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np

from src.task.quest_clearance import EscortSteering
from src.task.quest_obstacle import steer_past_obstacle
from src.task.quest_stars import checklist_star


class TestQuestClearance(unittest.TestCase):
    def setUp(self):
        self.idle = self.enterContext(patch('src.task.quest_clearance.player_idle', return_value=True))
        self.track = EscortSteering()
        self.task = Mock(_current_direction='w', _last_progress_time=0.)
        self.task.width_of_screen.side_effect = lambda v: round(v * 1920)
        self.task.height_of_screen.side_effect = lambda v: round(v * 1080)
        self.task._stop_all_movement.side_effect = lambda: setattr(self.task, '_current_direction', None)
        self.task._steer_direction.side_effect = lambda key: setattr(self.task, '_current_direction', key)
        self.draw_star(1208)

    def draw_star(self, x, background=40):
        frame = np.full((1080, 1920, 3), background, np.uint8)
        cv2.circle(frame, (x, 478), 14, (161, 238, 249), 2)
        cv2.circle(frame, (x, 478), 4, (255, 255, 255), -1)
        self.task.frame = frame

    def step(self, now, distance=13):
        self.track.advance(self.task, now, distance, 20)

    def test_right_hand_star_and_reacquire_after_sidestep(self):
        self.step(0)
        self.step(1.9)
        self.task.send_key.assert_not_called()
        self.step(2.1)
        self.task.send_key.assert_called_once_with('d', down_time=.20, after_sleep=.08)
        self.assertIsNone(self.task._current_direction)
        self.step(2.5, 10)
        self.assertEqual(self.task._current_direction, 'w')
        self.assertEqual(self.track.attempts, 0)

    def test_left_hand_star(self):
        self.draw_star(712)
        self.step(0)
        self.step(2.1)
        self.task.send_key.assert_called_once_with('a', down_time=.20, after_sleep=.08)

    def test_stationary_retries_then_yields_without_looping(self):
        for i in range(20):
            self.step(i)
        self.assertEqual([(c.args[0], c.kwargs['down_time']) for c in self.task.send_key.call_args_list],
                         [('d', .20), ('d', .36), ('d', .55)])
        self.task._wait_for_player.assert_not_called()
        self.step(20)
        self.task._wait_for_player.assert_called_once_with('stalled', 13)

    def test_motion_or_manual_input_prevents_sidestep(self):
        self.step(0)
        self.draw_star(1208, 80)
        self.step(2.2)
        self.step(4.5, 12)
        self.idle.return_value = False
        self.step(7, 12)
        self.task.send_key.assert_not_called()
        self.assertIsNone(self.task._current_direction)

    @patch('src.task.quest_obstacle.player_idle', return_value=True)
    def test_normal_navigation_regains_control_after_clearing_door(self, idle):
        self.task._follow_track = self.track
        self.assertFalse(steer_past_obstacle(self.task, 0, 13, 20))
        self.assertTrue(steer_past_obstacle(self.task, 2.2, 13, 20))
        self.task.send_key.assert_called_once_with('d', down_time=.20, after_sleep=.08)
        self.assertTrue(steer_past_obstacle(self.task, 2.7, 13, 20))
        self.assertEqual(self.task._current_direction, 'w')
        self.assertFalse(steer_past_obstacle(self.task, 3.2, 10, 20))
        self.assertEqual(self.track.attempts, 0)

    def test_multiple_stars_ignore_larger_gold_decoration(self):
        frame = self.task.frame
        cv2.circle(frame, (650, 822), 21, (45, 205, 250), -1)
        cv2.circle(frame, (1500, 530), 14, (161, 238, 249), 2)
        cv2.circle(frame, (1500, 530), 4, (255, 255, 255), -1)
        self.assertEqual(checklist_star(frame).center(), (1208, 478))
