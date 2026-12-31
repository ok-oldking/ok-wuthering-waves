import unittest
from unittest.mock import Mock, patch

from ok import Box
from src.task.quest_targets import approach_checklist, select_checklist_target, checklist_recovery


class TestChecklistWalk(unittest.TestCase):
    def setUp(self):
        self.marker = self.enterContext(patch('src.task.quest_targets.checklist_star',
                                              return_value=Box(1212, 794, 28, 28)))
        self.idle = self.enterContext(patch('src.task.quest_targets.player_idle', return_value=True))
        q = self.q = Mock(_last_progress_time=0.)
        q.width_of_screen.side_effect = lambda v: round(v * 1920)
        q.height_of_screen.side_effect = lambda v: round(v * 1080)
        q.read_quest_hud.return_value = ('和乘客交谈(0/3)', None, None)
        q.find_one.return_value = None

    def test_confirm_newly_located_star_then_turn_and_reacquire(self):
        q = self.q
        self.assertIsNone(checklist_recovery(q, Mock(reason='stalled')))
        self.assertEqual(checklist_recovery(q, Mock(reason='marker'))[-1], (30, 20))
        approach_checklist(q, 1, 20)
        q.send_key.assert_called_once_with('s', down_time=.22, after_sleep=.08)
        q.middle_click.assert_called_once()
        self.marker.return_value = None
        approach_checklist(q, 2, 20)
        q.send_key.assert_called_once()

    def test_no_move_during_player_input_or_after_timeout(self):
        self.idle.return_value = False
        approach_checklist(self.q, 2, 20)
        self.idle.return_value = True
        approach_checklist(self.q, 21, 20)
        self.q._wait_for_player.assert_called_once_with('stalled', None)
        self.q.send_key.assert_not_called()


@patch('src.task.quest_targets.quest_stars', return_value=[Box(1043, 381, 28, 28)])
class TestQuestCounted(unittest.TestCase):
    def test_pair_distance_with_labeled_star_instead_of_first_row(self, marker):
        task = Mock()
        task.frame.shape = (1080, 1920, 3)
        near = Box(1298, 392, 28, 28)
        marker.return_value = [Box(1527, 463, 28, 28), near]
        task.ocr.side_effect = [[], [Box(1304, 430, 20, 20, name='5米')]]
        boxes = [Box(330, y, 22, 18, name=name) for y, name in [(340, '9米'), (371, '5米')]]
        hud = ('和乘客交谈(1/3)', 9, None)
        self.assertEqual(select_checklist_target(task, boxes, hud), ((hud[0], 5, None), near))

    def test_require_incomplete_checklist_and_centered_distance(self, marker):
        task = Mock()
        task.frame.shape = (1080, 1920, 3)
        task.ocr.return_value = [Box(1050, 420, 20, 20, name='52米')]
        hud = ('了解伤员的情况(0/3) | 与一位医护战士交谈', None, None)
        self.assertEqual(select_checklist_target(task, [], hud)[0], (hud[0], 52, None))
        task.ocr.return_value = [Box(1080, 420, 20, 20, name='12m')]
        self.assertEqual(select_checklist_target(task, [], hud)[0], hud)
        marker.return_value = None
        self.assertEqual(select_checklist_target(task, [], hud)[0], hud)

    def test_leave_normal_completed_and_already_labeled_objectives_alone(self, marker):
        for hud in [('任务（3/3）', None, None), ('Task', None, None), ('Task (1/3)', 5, None)]:
            self.assertEqual(select_checklist_target(Mock(), [], hud)[0], hud)
        marker.assert_not_called()
