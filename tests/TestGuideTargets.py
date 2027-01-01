import re
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

import cv2
import numpy as np

from ok.task.exceptions import WaitFailedException
from src.task import guide_targets as guide
from src.task.NightmareNestTask import NightmareNestTask
from src.task.TacetTask import TacetTask


def page(group, rows):
    """Build a partial page from annotated crops without game or account screenshots."""
    image = np.zeros((1080, 1920, 3), np.uint8)
    arrow = guide.template('boss_proceed')
    for number, y in rows.items():
        icon, title = guide.catalog(group)[number - 1]
        image[y-54:y-22, 888:1124] = title[:, :, None]
        image[y-30:y+30, 1790:1790+arrow.shape[1]] = arrow
        if group == guide.TACET:
            for x, cy, offset in ((782, y-29, 0), (819, y+23, 40)):
                patch = icon[offset:offset+56, offset:offset+56, :3]
                image[cy-24:cy+24, x-24:x+24] = cv2.resize(patch, (48, 48))
    return image


class TestGuideTargets(unittest.TestCase):
    def nest(self, group, numbers, rows, scroll=False):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.config = {guide.FARM: [group], guide.TARGETS: {group: numbers}}
        task._executor = SimpleNamespace(frame=page(group, rows))
        task.next_frame = lambda: task.frame
        task._use_named_nests = True
        task._nest_visits = {}
        task._nest_progress = {}
        task._unreachable_nests = set()
        task.height_of_screen = lambda value: int(value * 1080)
        task.width_of_screen = lambda value: int(value * 1920)
        task.queues = ([task.go_nightmare, task.go_nightmare_scroll] if group == guide.NIGHT
                       else [task.go_nest_scroll if scroll else task.go_nest])
        task.count_re = re.compile(r'(\d{1,2})/(\d{1,2})')
        task.ocr = Mock(side_effect=lambda *a, **kw: [
            SimpleNamespace(name='0/48', y=y+20, height=26) for y in rows.values()])
        for name in ('sleep', 'log_info', 'screenshot', 'log_warning'):
            setattr(task, name, Mock())
        return task

    def test_all_titles_and_set_icons_including_17_and_21(self):
        for group, names in guide.NAMES.items():
            for n in range(1, len(names)+1):
                with self.subTest(group=group, number=n):
                    frame = cv2.resize(page(group, {n: 450}), (1280, 720))
                    self.assertEqual({n: 450}, guide.GuideRows(frame, group).rows)

    def test_different_sets_reject_similar_titles(self):
        image = page(guide.TACET, {17: 400, 21: 600})
        image[340:460, 740:860] = image[540:660, 740:860]
        self.assertEqual({21: 600}, guide.GuideRows(image, guide.TACET).rows)

    def test_missing_first_row_does_not_shift_second(self):
        task = self.nest(guide.NEST, [1], {2: 577, 3: 730})
        self.assertIsNone(task.find_nest())
        task.config[guide.TARGETS][guide.NEST] = [2]
        self.assertEqual('Tacet Discord Nest:2', task.find_nest().cache_key)

    def test_scroll_overlap_and_independent_groups(self):
        task = self.nest(guide.NEST, [3, 4], {3: 353, 4: 574, 5: 726}, scroll=True)
        task._unreachable_nests.add('Tacet Discord Nest:3')
        self.assertEqual('Tacet Discord Nest:4', task.find_nest().cache_key)
        task.config[guide.TARGETS][guide.NIGHT] = [5]
        task.queues = [task.go_nightmare, task.go_nightmare_scroll]
        task.executor.frame = page(guide.NIGHT, {3: 353, 4: 574, 5: 726})
        self.assertEqual('Nightmare Purification:5', task.find_nest().cache_key)
        self.assertEqual([task.go_nightmare], task.queues)

    def test_progress_and_moving_row_are_not_clicked(self):
        task = self.nest(guide.NEST, [1], {1: 356})
        for progress in ('48/48', '0/0', '49/48', '1/2/3', '37/41 38/41', '-1/41'):
            task.ocr = Mock(return_value=[SimpleNamespace(name=progress, y=376, height=26)])
            self.assertIsNone(task.find_nest())
        task.ocr = Mock(return_value=[SimpleNamespace(name='0/48', y=376, height=26)])
        task.next_frame = lambda: page(guide.NEST, {1: 400})
        self.assertIsNone(task.find_nest())
        self.assertFalse(task._nest_visits)

    def test_partial_progress_resumes_and_only_progress_resets_visits(self):
        task = self.nest(guide.NEST, [3], {3: 356})
        key = f'{guide.NEST}:3'
        task.tr = str
        for current, count in ((37, 1), (37, 2), (38, 1), (39, 1), (40, 1)):
            task.ocr = Mock(side_effect=lambda *a, **kw: [
                SimpleNamespace(name=f'{current} / 41', y=376, height=26)])
            self.assertEqual(task.find_nest().cache_key, key)
            self.assertEqual(task._nest_visits[key], count)
        for progress in ('37/41', '40/43', '41/41'):
            task.ocr = Mock(return_value=[SimpleNamespace(name=progress, y=376, height=26)])
            self.assertIsNone(task.find_nest())

    def test_dynamic_total_and_stalled_row_do_not_block_next_target(self):
        task = self.nest(guide.NIGHT, [1, 2], {1: 356, 2: 577})
        task.tr = str
        task.ocr = Mock(side_effect=lambda *a, **kw: [
            SimpleNamespace(name='52／53', y=376, height=26),
            SimpleNamespace(name='1/48', y=597, height=26)])
        for _ in range(task.max_zero_progress_visits):
            self.assertEqual(task.find_nest().cache_key, f'{guide.NIGHT}:1')
        self.assertEqual(task.find_nest().cache_key, f'{guide.NIGHT}:2')
        self.assertIn(f'{guide.NIGHT}:1', task._unreachable_nests)

    def test_mismatched_or_duplicate_counts_never_click(self):
        task = self.nest(guide.NEST, [1], {1: 356})
        first = SimpleNamespace(name='37/41', y=376, height=26)
        second = SimpleNamespace(name='38/41', y=376, height=26)
        task.ocr = Mock(side_effect=[[first], [second]])
        self.assertIsNone(task.find_nest())
        task.ocr = Mock(return_value=[first, second])
        self.assertIsNone(task.find_nest())
        self.assertFalse(task._nest_visits)

    def test_missing_row_rechecks_only_pending_groups_once(self):
        task = self.nest(guide.NEST, [3], {1: 356})
        task.executor.method = SimpleNamespace(width=1920, height=1080)
        task.config[guide.FARM].append(guide.NIGHT)
        task.config[guide.TARGETS][guide.NIGHT] = [1, 2]
        with patch.object(NightmareNestTask, 'game_lang', 'zh_CN'):
            task._init_queue()
        task._unreachable_nests.add(f'{guide.NIGHT}:1')
        task._nest_progress[f'{guide.NIGHT}:2'] = (36, 36)
        task.openF2Book = Mock()
        task.open_boss_book = Mock()
        task.click = Mock()
        task.tr = str
        task.find_nest = Mock(return_value=None)
        self.assertIsNone(task.get_nest_to_go())
        self.assertEqual([call.args[0] for call in task.open_boss_book.call_args_list],
                         ['canxiang', 'canxiang', 'mengyan', 'mengyan', 'canxiang', 'canxiang'])
        task.log_warning.assert_called_once()
        self.assertIn('落渊南丘', task.log_warning.call_args.args[0])

    def test_locked_only_for_this_run(self):
        task = self.nest(guide.NEST, [1, 2], {1: 356, 2: 577})
        task.wait_in_team_and_world = Mock(return_value=True)
        first = task.find_nest()
        with patch.object(guide, 'map_text', return_value='附近信标无法快速到达'):
            self.assertFalse(task._travel_to_nest_or_skip(first))
        task.wait_in_team_and_world.assert_called_once_with(esc=True, time_out=12, raise_if_not_found=False)
        self.assertEqual('Tacet Discord Nest:2', task.find_nest().cache_key)
        task._unreachable_nests.clear()
        self.assertEqual(first.cache_key, task.find_nest().cache_key)

    def test_unconfirmed_world_does_not_reopen_book(self):
        task = Mock()
        task.wait_in_team_and_world.return_value = False
        with self.assertRaises(WaitFailedException):
            guide.return_to_world(task, 'map')
        task.openF2Book.assert_not_called()

    def test_tacet_retry_keeps_same_number_and_stops_on_locked_map(self):
        task = TacetTask.__new__(TacetTask)
        task.total_number = 22
        for name in ('info_set', 'openF2Book', 'open_boss_book', 'screenshot', 'log_info', 'wait_in_team_and_world'):
            setattr(task, name, Mock())
        with patch.object(guide.GuideRows, 'select') as select, \
                patch.object(guide, 'tacet_destination', side_effect=['unknown', 'team', 'locked']):
            self.assertTrue(task._enter_guide_target(15))
            self.assertFalse(task._enter_guide_target(22))
        self.assertEqual([15, 15, 22], [call.args[1] for call in select.call_args_list])
        task.openF2Book.assert_called_once()

    def test_unknown_row_never_uses_a_map_button(self):
        task = TacetTask.__new__(TacetTask)
        task.total_number = 22
        for name in ('info_set', 'openF2Book', 'open_boss_book', 'screenshot', 'log_info', 'wait_in_team_and_world'):
            setattr(task, name, Mock())
        with patch.object(guide.GuideRows, 'select', side_effect=guide.TargetNotFound), \
                patch.object(guide, 'tacet_destination') as destination:
            self.assertFalse(task._enter_guide_target(15))
        destination.assert_not_called()

    def test_legacy_empty_categories_keep_both_groups(self):
        for config in ({}, {guide.FARM: []}, {guide.FARM: None}):
            with self.subTest(config=config):
                task = NightmareNestTask.__new__(NightmareNestTask)
                task.config = config
                task._init_queue()
                self.assertEqual(task.queues, [task.go_nest, task.go_nest_scroll,
                                               task.go_nightmare, task.go_nightmare_scroll])

    def test_explicit_category_stays_restricted(self):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.config = {guide.FARM: [guide.NIGHT]}
        task._init_queue()
        self.assertEqual(task.queues, [task.go_nightmare, task.go_nightmare_scroll])

    def test_unsupported_layout_does_not_expand_filter(self):
        task = NightmareNestTask.__new__(NightmareNestTask)
        task.config = {guide.FARM: [guide.NEST], guide.TARGETS: {guide.NEST: [2]}}
        task.log_warning = Mock()
        with patch.object(NightmareNestTask, 'game_lang', 'en_US'):
            task._init_queue()
        self.assertEqual([], task.queues)
