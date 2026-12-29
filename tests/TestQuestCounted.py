import unittest
from unittest.mock import Mock, patch

from ok import Box
from src.task.quest_counted import checklist_hud


@patch('src.task.quest_counted.follow_marker', return_value=Box(1043, 381, 28, 28))
class TestQuestCounted(unittest.TestCase):
    def test_require_incomplete_checklist_and_centered_distance(self, marker):
        task = Mock()
        task.ocr.return_value = [Box(1050, 420, 20, 20, name='52米')]
        hud = ('了解伤员的情况(0/3) | 与一位医护战士交谈', None, None)
        self.assertEqual(checklist_hud(task, hud), (hud[0], 52, None))
        task.ocr.return_value = [Box(1080, 420, 20, 20, name='12m')]
        self.assertEqual(checklist_hud(task, hud), hud)
        marker.return_value = None
        self.assertEqual(checklist_hud(task, hud), hud)

    def test_leave_normal_completed_and_already_labeled_objectives_alone(self, marker):
        for hud in [('任务（3/3）', None, None), ('Task', None, None), ('Task (1/3)', 5, None)]:
            self.assertEqual(checklist_hud(Mock(), hud), hud)
        marker.assert_not_called()
