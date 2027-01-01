import unittest
from types import SimpleNamespace
from unittest.mock import Mock

import cv2
import numpy as np

from ok import Box
from ok.feature.FeatureSet import FeatureSet
from src.task.BaseWWTask import BaseWWTask


class TestBookScroll(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Four real handbook rows. Repeat the first three below the fold so
        # the fourth title stays unique as the viewport moves.
        image = cv2.imread('ok_templates/5.png')
        cls.list_image = np.vstack((image[:955], image[358:806]))

    def make_task(self, size, offsets):
        width, height = size
        offsets = iter(offsets)

        def viewport(offset):
            frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
            frame[206:955] = self.list_image[206 + offset:955 + offset]
            return cv2.resize(frame, size)

        task = BaseWWTask.__new__(BaseWWTask)
        task._executor = SimpleNamespace(frame=viewport(0), feature_set=FeatureSet(
            False, None, 0.002, 0.002, template_folder='assets/templates'))
        task._find_book_scroll_top = lambda: 0.196
        task.box_of_screen = lambda x, y, x2, y2: Box(
            round(x * width), round(y * height), round((x2 - x) * width), round((y2 - y) * height))
        task.sleep = Mock()
        task.draw_boxes = Mock()
        task.wait_feature = Mock(return_value=SimpleNamespace(name='team_start_challenge'))
        task.tr = lambda message: message
        task.selected = []

        def click(target, y=None, **kwargs):
            if y is not None:
                task.executor.frame = viewport(next(offsets))
            else:
                task.selected.append(round((target.y + target.height / 2) * 1080 / height))

        task.click = Mock(side_effect=click)
        return task

    def test_forgery_fifth_retries_when_fourth_is_still_last(self):
        task = self.make_task((2560, 1440), [20, 150])
        self.assertTrue(task.click_on_book_target(5, 20, [5] * 4))
        self.assertEqual(task.click.call_count, 3)
        self.assertAlmostEqual(task.selected[0], 881, delta=3)

    def test_weekly_sixth_retries_then_skips_extra_visible_row(self):
        task = self.make_task((1366, 768), [150, 447])
        self.assertTrue(task.click_on_book_target(6, 9))
        self.assertEqual(task.click.call_count, 3)
        self.assertAlmostEqual(task.selected[0], 732, delta=3)

    def test_no_scroll_progress_never_clicks_a_destination(self):
        task = self.make_task((1920, 1080), [0, 0, 0])
        with self.assertRaisesRegex(Exception, 'boss_proceed'):
            task.click_on_book_target(5, 20, [5] * 4)
        self.assertEqual(task.click.call_count, 3)
        self.assertFalse(task.selected)
        task.wait_feature.assert_not_called()

    def test_ambiguous_title_never_falls_back_to_bottom_button(self):
        # Two visually identical rows remain visible across the scroll.
        self.list_image = self.list_image.copy()
        self.list_image[814:948, 740:1310] = self.list_image[664:798, 740:1310]
        task = self.make_task((1920, 1080), [150])
        with self.assertRaisesRegex(Exception, 'boss_proceed'):
            task.click_on_book_target(6, 9)
        self.assertFalse(task.selected)
        task.wait_feature.assert_not_called()

    def test_missing_initial_button_prevents_numbering_the_wrong_row(self):
        task = self.make_task((1920, 1080), [])
        task.executor.frame[540:630, 1750:1840] = 0
        with self.assertRaisesRegex(Exception, 'boss_proceed'):
            task.click_on_book_target(5, 20, [5] * 4)
        task.click.assert_not_called()

    def test_invalid_number_does_not_click(self):
        for number in (0, 10):
            with self.subTest(number=number):
                task = self.make_task((1920, 1080), [])
                with self.assertRaises(IndexError):
                    task.click_on_book_target(number, 9)
                task.click.assert_not_called()

    def test_three_visible_boss_rows_track_fourth_across_a_header(self):
        # First frame has rows 1/2/3. After the scroll, rows 2/3/4/5 are visible.
        task = self.make_task((1920, 1080), [])
        before = task.frame.copy()
        after = np.zeros_like(before)
        after[405:543] = before[720:858]

        def buttons(frame=None):
            centers = (416, 636, 789) if task.frame is before else (321, 474, 695, 848)
            return [Box(1800, y - 10, 20, 20) for y in centers]

        def scroll(target, y=None, **kwargs):
            if y is not None:
                task.executor.frame = after
            else:
                task.selected.append(target.y + target.height // 2)

        task.executor.frame = before
        task._book_proceed_buttons = buttons
        task.click = scroll
        self.assertTrue(task.click_on_book_target(4, 12))
        self.assertEqual(task.selected, [695])

    def test_missing_middle_button_is_not_a_three_row_layout(self):
        task = self.make_task((1920, 1080), [150])
        task.executor.frame[540:630, 1750:1840] = 0
        with self.assertRaisesRegex(Exception, 'boss_proceed'):
            task.click_on_book_target(4, 12)
        self.assertFalse(task.selected)

    def test_first_page_needs_no_scroll(self):
        task = self.make_task((1920, 1080), [])
        self.assertTrue(task.click_on_book_target(4, 20, [5] * 4))
        self.assertAlmostEqual(task.selected[0], 881, delta=3)

    def test_header_between_rows_retains_calibrated_scroll(self):
        task = self.make_task((1920, 1080), [150])
        self.assertTrue(task.click_on_book_target(5, 21, [4, 5, 5, 7]))
        self.assertAlmostEqual(task.selected[0], 881, delta=3)

    def test_field_boss_scrolls_past_the_first_three_rows_and_checks_the_target(self):
        task = self.make_task((1920, 1080), [])
        frame = task.executor.frame
        frame[:, 1867:1871] = 0
        frame[214:339, 1867:1871] = 255
        task.next_frame = lambda: frame
        buttons = [Box(1800, y - 30, 32, 60) for y in (425, 578, 730, 883)]
        task.find_feature = Mock(return_value=buttons)
        selected = []

        def click(target, y=None, **kwargs):
            if y is None:
                selected.append(target)
                return
            self.assertAlmostEqual(target, .973)
            self.assertTrue(.54 < y < .60)
            frame[:, 1867:1871] = 0
            frame[460:585, 1867:1871] = 255

        task.click = Mock(side_effect=click)
        self.assertTrue(task.click_on_book_target(11, 25))
        self.assertEqual(task.click.call_count, 2)
        self.assertEqual(selected, [buttons[2]])

    def test_unrecognized_initial_thumb_uses_original_number_paging(self):
        for size in ((1920, 1080), (1600, 1000)):
            for number in (2, 5, 17):
                with self.subTest(size=size, number=number):
                    task = self.make_task(size, [150])
                    task.executor.frame[:, -70:] = 0
                    rows = [Box(1300, y - 10, 20, 20) for y in (310, 460, 610, 760)]
                    task._book_proceed_buttons = Mock(return_value=rows)
                    task._first_scroll_target = Mock(return_value=rows[2])
                    self.assertTrue(task.click_on_book_target(number, 25))
                    self.assertIs(task.click.call_args.args[0], rows[{2: 1, 5: 2, 17: 3}[number]])
                    self.assertEqual(task.click.call_count, 2 if number == 17 else 1)

    def test_field_boss_bottom_row_and_failure_modes(self):
        for case in ('last', 'missing', 'moving', 'ambiguous', 'lost_after_scroll'):
            with self.subTest(case=case):
                task = self.make_task((1920, 1080), [])
                frame = task.executor.frame
                frame[:, 1867:1871] = 0
                frame[824:950, 1867:1871] = 255
                task.next_frame = lambda: frame.copy()
                rows = [Box(1800, y - 30, 32, 60) for y in (294, 447, 600, 753, 906)]
                task.find_feature = Mock(return_value=rows)
                if case == 'last':
                    self.assertTrue(task.click_on_book_target(25, 25))
                    self.assertEqual(task.selected, [906])
                    continue
                if case == 'missing':
                    task.find_feature.return_value = rows[:-1]
                    task.click = Mock()
                if case == 'ambiguous':
                    rows.append(Box(1800, 880, 32, 60))
                if case == 'lost_after_scroll':
                    frame[:, 1867:1871] = 0
                    frame[214:339, 1867:1871] = 255
                    task.click = Mock(side_effect=lambda *a, **kw: frame.fill(0))
                if case == 'moving':
                    task.find_feature.side_effect = [rows, [Box(1800, 866, 32, 60)]]
                with self.assertRaisesRegex(Exception, 'boss_proceed'):
                    task.click_on_book_target(25, 25)
                task.wait_feature.assert_not_called()
                self.assertFalse(task.selected)
                if case == 'missing':
                    for args, _ in task.click.call_args_list:
                        self.assertIsInstance(args[0], float)
