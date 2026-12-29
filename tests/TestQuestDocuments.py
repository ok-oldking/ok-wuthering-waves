import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from src.task.quest_documents import close_train_schedule


class TestQuestDocuments(unittest.TestCase):
    def test_close_only_recognized_train_schedule(self):
        for title in ('《列车途经站点表》', '《列車途經站點表》', 'Train Schedule'):
            with self.subTest(title=title):
                task = Mock()
                task.ocr.return_value = [SimpleNamespace(name=title)]
                self.assertTrue(close_train_schedule(task))
                task.click.assert_called_once_with(task.find_one.return_value, after_sleep=0.6)

    def test_shared_close_icon_is_insufficient(self):
        task = Mock()
        for lines in (None, [], [SimpleNamespace(name='队伍编成')]):
            task.ocr.return_value = lines
            self.assertFalse(close_train_schedule(task))
        task.click.assert_not_called()

    def test_no_ocr_without_close_icon(self):
        task = Mock()
        task.find_one.return_value = None
        self.assertFalse(close_train_schedule(task))
        task.ocr.assert_not_called()
        task.click.assert_not_called()
