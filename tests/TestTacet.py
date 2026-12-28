import os
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np

from config import config
from ok.test.TaskTestCase import TaskTestCase
from src.task.EchoBoxMixin import EchoBoxMixin
from src.task.TacetTask import TacetTask

config['debug'] = True


class TestTacetBookOrder(unittest.TestCase):
    def test_first_region_and_one_based_targets(self):
        task = TacetTask(Mock(), Mock())
        task.info_set = Mock()
        task.click_on_book_target = Mock()
        for number in (1, 15, 22):
            task.teleport_to_tacet(number - 1)
            task.click_on_book_target.assert_called_with(number, 22, [1, 4, 5, 5, 7])
        self.assertEqual(task.door_walk_method[9], [])
        self.assertEqual(task.door_walk_method[10], [['a', 0.3]])
        self.assertEqual(task.door_walk_method[11], [['d', 0.6]])
        self.assertEqual(task.door_walk_method[12][0], ['a', 1.5])

    def test_invalid_target_never_clicks(self):
        task = TacetTask(Mock(), Mock())
        task.tr = str
        task.info_set = Mock()
        task.click_on_book_target = Mock()
        for index in (-1, 22):
            with self.assertRaises(IndexError):
                task.teleport_to_tacet(index)
        task.click_on_book_target.assert_not_called()


class TestTacet(TaskTestCase):
    task_class = TacetTask
    config = config

    def test_find_treasure_icon(self):
        self.set_image('tests/images/treasure.png')
        treasure = self.task.find_treasure_icon()
        self.logger.info(f'find_treasure_icon1 {treasure}')
        self.assertIsNotNone(treasure)

        self.set_image('tests/images/treasure2.png')
        treasure = self.task.find_treasure_icon()
        self.logger.info(f'find_treasure_icon2 {treasure}')
        self.assertIsNotNone(treasure)

    def test_find_treasure_icon_at_every_pixel_phase(self):
        # Cropped from the 1440p frame in #1938: on odd pixels it scores only 0.79 after downscaling to 720p.
        icon = cv2.imread('tests/images/treasure_icon_1440p.png')
        for dx in (0, 1):
            for dy in (0, 1):
                with self.subTest(dx=dx, dy=dy), tempfile.TemporaryDirectory() as folder:
                    frame = np.full((1440, 2560, 3), 60, np.uint8)
                    frame[584 + dy:584 + dy + icon.shape[0], 1236 + dx:1236 + dx + icon.shape[1]] = icon
                    path = os.path.join(folder, 'frame.png')
                    cv2.imwrite(path, frame)
                    self.set_image(path)
                    self.assertIsNotNone(self.task.find_treasure_icon())


class TestEchoBoxBagTitle(unittest.TestCase):

    def test_english_bag_tab_titles(self):
        # The English client titles this tab "Valuables" (#1922).
        for title, expected in (('Valuables 54/1000', True), ('Special', True), ('Weapons 12/1000', False)):
            task = SimpleNamespace(game_lang='en_US', GAME_TEXT=EchoBoxMixin.GAME_TEXT,
                                   ocr=lambda *_, match: match.search(title))
            self.assertEqual(expected, EchoBoxMixin.is_special_inventory(task), title)


if __name__ == '__main__':
    unittest.main()
