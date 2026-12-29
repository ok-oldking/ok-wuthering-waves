import unittest

from src.task.quest_navigation import is_new_waypoint


class TestQuestNavigation(unittest.TestCase):
    def test_short_battlefield_leg_after_marker_disappears(self):
        self.assertTrue(is_new_waypoint(7, 26, 7.35))
        self.assertFalse(is_new_waypoint(26, 26, 7.35))

    def test_large_jump_without_interlude(self):
        self.assertTrue(is_new_waypoint(8, 29, 0))

    def test_missing_marker_alone_or_detour_is_not_progress(self):
        for previous, current, gap in (
            (None, 26, 7), (7, 26, 0), (7, 26, 0.8), (7, 9, 7),
            (19, 19, 7), (19, 30, 7), (26, 19, 7),
        ):
            with self.subTest(previous=previous, current=current, gap=gap):
                self.assertFalse(is_new_waypoint(previous, current, gap))
