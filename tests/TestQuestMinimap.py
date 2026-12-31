import unittest

from src.task.quest_minimap import inside_minimap


class TestQuestMinimap(unittest.TestCase):
    def test_train_lights_outside_circular_rim(self):
        # Observed components relative to the 186 x 185 minimap crop at 1080p.
        for box in [(125, 176, 16, 9), (159, 13, 10, 19), (3, 28, 6, 37)]:
            with self.subTest(box=box):
                self.assertFalse(inside_minimap(186, 185, *box))

    def test_near_edge_and_domain_markers_scale_with_map(self):
        for scale in (1, 2):
            for box in [(124, 164, 16, 16), (119, 57, 20, 20)]:
                self.assertTrue(inside_minimap(186 * scale, 185 * scale, *(v * scale for v in box)))
