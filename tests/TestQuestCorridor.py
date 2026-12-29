import unittest
from unittest.mock import Mock

import numpy as np

from ok import Box
from src.task.quest_corridor import corridor_offset, corridor_progress, walk_corridor
from src.task.quest_handover import ManualWait


class TestQuestCorridor(unittest.TestCase):
    def setUp(self):
        self.q = Mock(_last_objective='继续向前', _corridor_step=None,
                      frame=np.zeros((1080, 1920, 3), dtype=np.uint8))
        self.q.world_marker_candidates.return_value = [(400, Box(1376, 558, 36, 36))]
        self.q.find_one.return_value = None
        self.q.read_quest_hud.return_value = ('继续向前', 3, None)
        self.q._has_prompt.return_value = False

    def test_distance_and_star_must_both_advance_and_settle(self):
        q = self.q
        wait = ManualWait('stalled', q._last_objective, 4, False)
        self.assertIsNone(corridor_progress(q, wait, .23))
        self.assertIsNone(corridor_progress(q, wait, -.296))
        sample = corridor_progress(q, wait, .296)
        self.assertFalse(wait.confirm(sample))
        q.read_quest_hud.return_value = ('继续向前', 4, None)
        self.assertFalse(wait.confirm(corridor_progress(q, wait, .296)))
        self.assertFalse(wait.confirm(sample))
        self.assertFalse(wait.confirm(sample))
        self.assertTrue(wait.confirm(sample))
        q.send_key.assert_not_called()

    def test_two_stationary_steps_yield_without_turning_camera(self):
        q = self.q
        for _ in range(3):
            self.assertTrue(walk_corridor(q, 3))
        self.assertEqual(q.send_key.call_count, 2)
        q.send_key.assert_called_with('d', down_time=.38)
        q.middle_click.assert_not_called()
        q._wait_for_player.assert_called_once_with('stalled', 3)

    def test_no_override_on_minimap_other_objective_or_ambiguous_stars(self):
        q = self.q
        self.assertIsNone(corridor_offset(q, '探索大厅', q.frame))
        q.frame[90:100, 100:110] = 255
        self.assertFalse(walk_corridor(q, 3))
        q.frame[:] = 0
        q.world_marker_candidates.return_value.append((630, Box(1400, 560, 36, 36)))
        self.assertFalse(walk_corridor(q, 3))
        q.send_key.assert_not_called()
