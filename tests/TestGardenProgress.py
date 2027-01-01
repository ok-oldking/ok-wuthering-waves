import unittest
from unittest.mock import Mock, patch

from ok import Box
from src.task.GardenTask import GardenTask
from src.task.WWOneTimeTask import WWOneTimeTask


class TestGardenProgress(unittest.TestCase):
    def setUp(self):
        self.task = object.__new__(GardenTask)
        self.task.tr = str
        self.task.log_info = Mock()
        self.task.ocr = Mock()

    def test_guide_reads_current_points_without_filtering_out_the_label(self):
        for points, expected in ((0, False), (120, False), (5999, False), (6000, True)):
            for labels in ([str(points), '游历值'], ['遊歷值', str(points)], [f'{points}/6000']):
                with self.subTest(labels=labels):
                    self.task.ocr.return_value = [Box(20, i * 30, 60, 22, name=s) for i, s in enumerate(labels)]
                    self.assertIs(self.task.is_weekly_garden_completed(), expected)
                    self.task.ocr.assert_called_with(0.102, 0.793, 0.284, 0.956)

    def test_guide_microprint_below_the_label(self):
        # CPU OCR on two 2560x1440 guide frames. Tiny print sits directly below the label.
        for score, value, label, extra, text, confidence, expected in (
                ('0', (492, 1205, 48, 66), (494, 1287, 105, 45), (499, 1333, 98, 10), '22 7??', 0.59, False),
                ('6000', (491, 1203, 169, 69), (492, 1287, 106, 42), (498, 1331, 99, 12), '2', 0.63, True)):
            with self.subTest(score=score):
                boxes = [Box(*value, name=score), Box(*label, name='游历值'),
                         Box(*extra, name=text, confidence=confidence)]
                self.task.ocr.return_value = boxes
                self.assertIs(self.task.is_weekly_garden_completed(), expected)
                self.assertIsNone(self.task._garden_status(boxes))
                for index in (0, 1):
                    boxes[index].confidence = 0.7
                    self.assertIsNone(self.task._garden_status(boxes, guide=True))
                    boxes[index].confidence = 1
                self.assertIsNone(self.task._garden_status(boxes + [boxes[-1]], guide=True))

    def test_guide_preserves_ambiguous_extra_readings(self):
        for x, y, width, height, text, confidence in (
                (514, 1334, 82, 7, '2', 0.9), (514, 1334, 82, 29, '2', 0.6),
                (514, 1326, 82, 7, '2', 0.6), (514, 1360, 82, 7, '2', 0.6),
                (318, 1334, 82, 7, '2', 0.6), (524, 1334, 82, 7, '2', 0.6),
                (514, 1334, 82, 7, '6 000', 0.6), (514, 1334, 18, 7, '2', 0.6),
                (514, 1334, 82, 7, '6000', 0.6), (514, 1334, 82, 7, '0／6000', 0.6),
                (514, 1334, 82, 7, '游历值', 0.6), (514, 1334, 82, 7, '已达到上限', 0.6)):
            with self.subTest(x=x, y=y, height=height, text=text, confidence=confidence):
                boxes = [Box(494, 1208, 44, 60, name='0'), Box(493, 1286, 107, 45, name='游历值'),
                         Box(x, y, width, height, name=text, confidence=confidence)]
                self.assertIsNone(self.task._garden_status(boxes, guide=True))

    def test_results_use_only_weekly_progress(self):
        # The last row of ok_templates/33.png follows days and two income rows.
        rows = ['總天數', '31', '累計達到最高收益', '15353', '最大日收益', '1670', '本週遊歷值']
        self.assertFalse(self.task.is_garden_done(rows + ['2000/6000']))
        self.assertTrue(self.task.is_garden_done(rows + ['6000/6000']))
        self.assertTrue(self.task.is_garden_done(rows + ['已達到上限']))
        self.assertTrue(self.task.is_garden_done(['本周游历值已达到上限']))
        self.assertTrue(self.task.is_garden_done(['Weekly Points', 'Limit Reached']))
        self.assertFalse(self.task.is_garden_done(['0／6000']))
        self.assertFalse(self.task.is_garden_done(['120 / 6000']))

    def test_split_fraction_must_be_on_one_row(self):
        row = [Box(10 + 70 * i, 12, 64, 22, name=s) for i, s in enumerate(('6000', '/', '6000'))]
        self.assertTrue(self.task.is_garden_done(row))
        row[0].name = '120'
        self.assertFalse(self.task.is_garden_done(row))
        row[-1].y += 40
        self.assertIsNone(self.task._garden_status(row))

    def test_unrelated_boxes_cannot_supply_a_label_or_denominator(self):
        for x, y in ((250, 40), (20, 160), (250, 10)):
            for value, label in (('6000', '游历值'), ('遊歷值', '2000')):
                boxes = [Box(20, 10, 60, 22, name=value), Box(x, y, 60, 22, name=label)]
                self.assertIsNone(self.task._garden_status(boxes, guide=True))
        wrong_order = [Box(170, 10, 60, 22, name='2000'), Box(0, 10, 10, 22, name='/'),
                       Box(60, 10, 60, 22, name='6000')]
        self.assertIsNone(self.task._garden_status(wrong_order))
        wrong_row = [Box(20, 10, 90, 22, name='本周游历值'), Box(390, 88, 100, 22, name='120/6000')]
        self.assertIsNone(self.task._garden_status(wrong_row))

    def test_ambiguous_or_unrelated_text_never_establishes_progress(self):
        for labels in ([], ['6000'], ['已达到上限'], ['目标', '6000'], ['票券', '6000/6000'],
                       ['16000'], ['60000'], ['-6000/6000'], ['6001/6000'], ['6000/60000'],
                       ['6000/6000次'], ['16000/6000'], ['1.6000/6000'], ['6000', '6000'],
                       ['本周游历值', '0/6000', '6000/6000'], ['游历值', '6000', '游历值'],
                       ['已达到上限', '本周游历值', '120/6000']):
            for guide in (False, True):
                with self.subTest(labels=labels, guide=guide):
                    self.assertIsNone(self.task._garden_status(labels, guide=guide))

    @patch.object(WWOneTimeTask, 'run')
    def test_unknown_scores_never_start_or_restart_a_run(self, _startup):
        t = self.task
        t.ensure_main = Mock()
        t.open_garden_weekly_page = Mock()
        t.sleep = Mock()
        t.click = Mock()
        t.find_best_garden_feature = Mock(return_value=None)
        t.find_one = Mock(side_effect=['restart', 'back'])
        t.ocr.side_effect = [[], ['120', '游历值'], []]
        with self.assertRaises(RuntimeError):
            t.run()
        t.click.assert_not_called()
        with self.assertRaises(RuntimeError):
            t.run()
        t.click.assert_called_once_with(0.246, 0.486, after_sleep=1)
        self.assertFalse(any(kwargs.get('notify') for _, kwargs in t.log_info.call_args_list))
