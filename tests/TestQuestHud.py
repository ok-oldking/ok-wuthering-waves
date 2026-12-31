import unittest
from types import SimpleNamespace

from unittest.mock import Mock

from ok import Box
from src.task.quest_exploration import labeled_exploration_marker
from src.task.quest_hud import parse_quest_hud


def box(x, y, text):
    return SimpleNamespace(x=x, y=y, height=24, name=text)


class TestQuestHud(unittest.TestCase):
    def test_exploration_uses_only_distance_under_star(self):
        task = Mock()
        task.height_of_screen.return_value = 36
        star = Box(658, 243, 36, 35)
        task.world_marker_candidates.return_value = [(900, Box(307, 227, 46, 33)), (200, star)]
        task.ocr.return_value = [Box(650, 278, 52, 24, name='16米')]
        self.assertEqual(labeled_exploration_marker(task, '继续探索大厅车厢'), (star, 16))
        task.ocr.return_value = [Box(620, 278, 35, 24, name='10m')]
        self.assertEqual(labeled_exploration_marker(task, 'Explore the lounge'), (None, None))
        task.ocr.reset_mock()
        self.assertEqual(labeled_exploration_marker(task, '查看站点表'), (None, None))
        task.ocr.assert_not_called()

    def test_train_distances_precede_labels_in_ocr_order(self):
        boxes = [box(61, 268, '（可选）看看墙壁上的挂画'), box(323, 267, '14米'),
                 box(55, 302, '前往迷途之站'), box(322, 300, '8米')]
        self.assertEqual(parse_quest_hud(boxes), ('前往迷途之站', 8, None))

    def test_optional_row_below_does_not_supply_distance(self):
        boxes = [box(50, 260, 'Follow Lily'), box(50, 295, '(Optional) Talk'), box(310, 296, '12m')]
        self.assertEqual(parse_quest_hud(boxes), ('Follow Lily', None, None))

    def test_inline_distance_and_elevation(self):
        boxes = [box(50, 260, '（可選）查看掛畫 10米'), box(50, 295, '前往車站 8米▼')]
        self.assertEqual(parse_quest_hud(boxes), ('前往車站', 8, 'down'))

    def test_split_label_reads_left_to_right(self):
        boxes = [box(145, 268, '前往迷途之站'), box(55, 270, '跟随莉莉，'), box(55, 303, '5米')]
        self.assertEqual(parse_quest_hud(boxes), ('跟随莉莉， | 前往迷途之站', 5, None))
