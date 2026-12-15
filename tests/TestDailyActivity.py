import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from src.task.DailyTask import DailyTask


class TestDailyActivity(unittest.TestCase):
    def setUp(self):
        self.task = object.__new__(DailyTask)
        self.task.tr = str
        self.task.log_info = Mock()
        self.task.openF2Book = Mock()
        self.task.click = Mock()
        self.task.info_set = Mock()

    def test_daily_completion_accepts_activity_above_reward_threshold(self):
        for score, completed in ((0, False), (99, False), (100, True), (120, True)):
            with self.subTest(score=score):
                self.task.ocr = Mock(side_effect=[
                    [SimpleNamespace(name='40/180')],
                    [SimpleNamespace(name=str(score))],
                ])
                self.assertEqual(self.task.open_daily(), (40, completed))
                self.task.info_set.assert_called_with('total daily points', score)

    def test_activity_reader_rejects_missing_or_ambiguous_values(self):
        for values in ([], ['100', '120'], ['20/100']):
            with self.subTest(values=values):
                self.task.ocr = Mock(return_value=[SimpleNamespace(name=value) for value in values])
                self.assertIsNone(self.task._read_daily_points())
