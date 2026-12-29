import unittest
from types import SimpleNamespace

from src.task.quest_hud import parse_quest_hud


def box(x, y, text):
    return SimpleNamespace(x=x, y=y, height=24, name=text)


class TestQuestHud(unittest.TestCase):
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
