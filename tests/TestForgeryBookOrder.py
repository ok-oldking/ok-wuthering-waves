import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np

from src.task import guide_targets as guide
from src.task.ForgeryTask import ForgeryTask


def page(thumb, rows, height=1080):
    """Rebuild the guide from button positions, without player screenshots."""
    image = np.zeros((height, 1920, 3), np.uint8)
    arrow = guide.template('boss_proceed')
    image[thumb[0]:thumb[1]+1, 1867:1871] = 210
    for number, y in rows.items():
        image[y-30:y+30, 1807:1840] = arrow
        cv2.putText(image, f'Domain {number}', (892, y - 28), cv2.FONT_HERSHEY_SIMPLEX, .8, (220, 220, 220), 2)
    return image


FIRST = {1: 356, 2: 509, 3: 662, 4: 815}
CROSS = {6: 410, 7: 563, 8: 716, 9: 869}
LAST = {21: 266, 22: 419, 23: 572, 24: 725, 25: 878}


class TestForgeryBookOrder(unittest.TestCase):
    def setUp(self):
        self.task = ForgeryTask(Mock(), Mock())
        self.task.tr = str
        for method in ('open_boss_book', 'info_set', 'sleep', 'click',
                       'click_team_challenge', 'wait_in_team_and_world'):
            setattr(self.task, method, Mock())

        self.task.wait_feature = Mock(return_value=SimpleNamespace(name='team_start_challenge'))
        self.task.next_frame = lambda: self.task.frame

    def test_all_five_regions_keep_one_based_numbers(self):
        # Measured thumb bounds and complete arrow centers for eight F2 views.
        views = [
            ((212, 341), FIRST),
            ((322, 450), {5: 355, 6: 576, 7: 729, 8: 882}),
            ((429, 557), {8: 284, 9: 437, 10: 590, 11: 810}),
            ((545, 673), {12: 314, 13: 467, 14: 620, 15: 773}),
            ((628, 757), {15: 307, 16: 527, 17: 680, 18: 833}),
            ((698, 827), {17: 287, 18: 440, 19: 593, 20: 746}),
            ((787, 916), {20: 250, 21: 471, 22: 624, 23: 777}),
            ((823, 952), LAST),
        ]
        frames = [page(*view) for view in views]
        selected = []

        def click(x, y, **kwargs):
            nonlocal current
            if x == 1869:
                start, end = views[current][0]
                goal = (start + end) / 2 + y - (start if y < start else end)
                current = min(range(len(views)), key=lambda i: abs(sum(views[i][0]) / 2 - goal))
                self.task.executor.frame = frames[current]
            elif x != .891:
                self.assertEqual(x, 1823)
                selected.extend(i for i, center in views[current][1].items() if y == center)

        self.task.click.side_effect = click
        for number in range(1, 26):
            with self.subTest(number=number):
                current = 0
                self.task.executor.frame = frames[0]
                self.task.teleport_into_domain(number, daily=number % 2 == 0)
                self.task.info_set.assert_called_with('Teleport to Forgery Challenge', number)
                self.assertEqual(selected, list(range(1, number + 1)))

    def replay(self, number, initial, after_scroll=None):
        self.task.executor.frame = initial
        hits = []
        scrolls = []

        def click(x, y, **kwargs):
            if x == .891:
                return  # Existing travel action, after selection.
            if x == 1869:
                self.assertIsNotNone(after_scroll)
                self.assertTrue(342 < y <= 950)
                scrolls.append(y)
                self.task.executor.frame = after_scroll
            else:
                hits.append((x, y))

        self.task.click.side_effect = click
        self.task.teleport_into_domain(number)
        self.assertEqual(len(scrolls), int(after_scroll is not None))
        return hits

    def test_five_visible_buttons_need_no_scroll(self):
        rows = {**FIRST, 5: 968}
        for number, y in rows.items():
            with self.subTest(number=number):
                self.assertEqual(self.replay(number, page((212, 387), rows, 1200)), [(1823, y)])

    def test_four_visible_buttons_then_fifth(self):
        scrolled = page((322, 450), {5: 355, 6: 576, 7: 729, 8: 882})
        self.assertEqual(self.replay(5, page((212, 341), FIRST), scrolled), [(1823, 355)])

    def test_cross_group_sixth_is_not_the_last_button(self):
        scrolled = page((351, 480), CROSS)
        self.assertEqual(self.replay(6, page((212, 341), FIRST), scrolled), [(1823, 410)])

    def test_both_ends_of_last_group(self):
        for number in (21, 25):
            with self.subTest(number=number):
                hits = self.replay(number, page((212, 341), FIRST), page((823, 952), LAST))
                self.assertEqual(hits, [(1823, LAST[number])])

    def test_unconfirmed_rows_never_travel(self):
        valid = page((351, 480), CROSS)
        missing = page((351, 480), {7: 563, 8: 716, 9: 869})
        changed = valid.copy()
        changed[350:390, 880:1100] = 0
        cv2.putText(changed, 'Other', (892, 382), cv2.FONT_HERSHEY_SIMPLEX, .8, (220, 220, 220), 2)
        moved = page((349, 478), {i: y + 11 for i, y in CROSS.items()})
        for first, second in ((missing, missing), (valid, changed), (valid, moved), (valid, None),
                              (page((351, 550), CROSS), valid), (np.zeros_like(valid), valid)):
            with self.subTest():
                self.task.executor.frame = first
                self.task.next_frame = lambda: second
                with self.assertRaises(guide.TargetNotFound):
                    self.task.teleport_into_domain(6)
                self.task.click.assert_not_called()
                self.task.wait_feature.assert_not_called()
                self.task.click_team_challenge.assert_not_called()

    def test_scroll_stall_only_clicks_the_track(self):
        self.task.executor.frame = page((212, 341), FIRST)
        with self.assertRaises(guide.TargetNotFound):
            self.task.teleport_into_domain(6)
        self.assertEqual(self.task.click.call_count, 2)
        for call in self.task.click.call_args_list:
            self.assertEqual(call.args[0], 1869)
        self.task.wait_feature.assert_not_called()
        self.task.click_team_challenge.assert_not_called()

    def test_invalid_number_does_not_open_the_tab(self):
        for number in (-1, 0, 26, True, 2.5):
            with self.assertRaises(IndexError):
                self.task.teleport_into_domain(number)
        self.task.open_boss_book.assert_not_called()
        self.task.click.assert_not_called()
