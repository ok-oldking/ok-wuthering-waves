import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np

from ok import Box
from ok.feature.FeatureSet import FeatureSet
from src.Labels import Labels
from src.task.BaseWWTask import BaseWWTask
from src.task.boss_picker import _templates
from src.task.book_rows import WEEKLY_TOP

PITCH, HEADER = 153, 68
# Traditional Chinese client, 2560x1440, 2027-01-02: only rows 1 to 3 are complete on the first page.
WEEKLY_HEADERS = (1, 3, 5, 6, 9)


class FakeGuidebook:
    """A scrollable F2 list. Clicking the track moves the near edge of the thumb there."""

    def __init__(self, top, count, headers, size, jump_page=False, frozen=False):
        self.top, self.size, self.jump_page, self.frozen = top, size, jump_page, frozen
        self.offset, self.selected, self.scrolls = 0, [], 0
        rng = np.random.default_rng(7)
        button, = _templates((Labels.boss_proceed.value,))
        self.rows, y = [], 0
        for number in range(1, count + 1):
            y += HEADER * (number in headers)
            self.rows.append(y + PITCH // 2)
            y += PITCH
        self.content = np.full((y + 20, 1920, 3), 60, np.uint8)
        for row in self.rows:
            self.content[row - 66:row + 66, 740:1850] = 205
            noise = rng.integers(0, 255, (12, 50, 3), np.uint8)
            self.content[row - 48:row + 48, 757:1157] = cv2.resize(noise, (400, 96), interpolation=cv2.INTER_NEAREST)
            h, w = button.shape[:2]
            self.content[row - h // 2:row - h // 2 + h, 1823 - w // 2:1823 - w // 2 + w] = button[:, :, :3]
        self.view = 940 - top
        self.limit = len(self.content) - self.view
        self.track = 951 - top
        self.thumb = round(self.track * self.view / len(self.content))

    def frame(self):
        image = np.full((1080, 1920, 3), 30, np.uint8)
        offset = round(self.offset)
        image[self.top:940] = self.content[offset:offset + self.view]
        start = self.top + round(self.offset / self.limit * (self.track - self.thumb))
        image[:, 1855:1880] = 30
        image[start:start + self.thumb, 1867:1871] = 230
        return cv2.resize(image, self.size)

    def click(self, x, y=None, **kwargs):
        scale = self.size[1] / 1080
        if y is None:
            center = (x.y + x.height / 2) / scale - self.top + self.offset
            self.selected.append(int(np.abs(np.array(self.rows) - center).argmin()) + 1)
            return
        self.scrolls += 1
        if self.frozen:
            return
        y = y * 1080 if y < 1 else y / scale
        start = self.top + self.offset / self.limit * (self.track - self.thumb)
        move = y - (start + self.thumb) if y > start + self.thumb else min(0, y - start)
        shift = self.view if self.jump_page else move * self.limit / (self.track - self.thumb)
        self.offset = float(np.clip(self.offset + shift, 0, self.limit))


def make_task(book):
    width, height = book.size
    features = FeatureSet(False, None, .002, .002, template_folder='assets/templates')
    task = BaseWWTask.__new__(BaseWWTask)
    task._executor = SimpleNamespace(feature_set=features, frame=book.frame(),
                                     method=SimpleNamespace(width=width, height=height))

    def refresh():
        task._executor.frame = book.frame()
        return task._executor.frame

    def click(*args, **kwargs):
        book.click(*args, **kwargs)
        refresh()

    task.next_frame = refresh
    task.click = click
    task.box_of_screen = lambda x, y, x2, y2, **kwargs: Box(
        round(x * width), round(y * height), round((x2 - x) * width), round((y2 - y) * height))
    task.width_of_screen = lambda value: int(value * width)
    task.height_of_screen = lambda value: int(value * height)
    task.sleep = task.draw_boxes = Mock()
    task.tr = str
    task.wait_feature = Mock(return_value=SimpleNamespace(name='team_start_challenge'))
    return task


class TestBookRows(unittest.TestCase):
    def select(self, number, headers, size=(2560, 1440)):
        book = FakeGuidebook(WEEKLY_TOP, 12, headers, size)
        make_task(book).click_on_book_target(number, 12, count_from=WEEKLY_TOP)
        return book.selected

    def test_every_weekly_boss_is_selected_across_headers(self):
        for size in ((1920, 1080), (2560, 1440)):
            for number in range(1, 13):
                with self.subTest(size=size, number=number):
                    self.assertEqual(self.select(number, WEEKLY_HEADERS, size), [number])

    def test_weekly_headers_may_change(self):
        for headers in ((), (1, 4, 7), (1, 2, 3)):
            for number in (4, 5, 6, 9, 12):
                with self.subTest(headers=headers, number=number):
                    self.assertEqual(self.select(number, headers), [number])

    def test_unverified_scroll_never_clicks_a_row(self):
        for option in ('jump_page', 'frozen'):
            book = FakeGuidebook(WEEKLY_TOP, 12, WEEKLY_HEADERS, (2560, 1440), **{option: True})
            with self.subTest(option=option), self.assertRaisesRegex(Exception, 'boss_proceed'):
                make_task(book).click_on_book_target(6, 12, count_from=WEEKLY_TOP)
            self.assertEqual(book.selected, [])
            self.assertGreater(book.scrolls, 0)


if __name__ == '__main__':
    unittest.main()
