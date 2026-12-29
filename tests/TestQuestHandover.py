import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from src.task.quest_handover import QuestHandover


class Inputs:
    def send_key(self, key, *args):
        self.events.append(key)
        return self.sent

    def send_key_down(self, key):
        self.events.append(key)


class Quest(QuestHandover, Inputs):
    enabled = True
    paused = False
    sent = True
    _last_objective = 'Enter the train'
    f_search_box = None
    tr = staticmethod(str)
    _normalize_objective_text = staticmethod(str.lower)
    _is_new_objective = staticmethod(lambda current, previous: current != previous)

    def __init__(self):
        self.executor = SimpleNamespace(current_task=self, paused=False, sleep=Mock())
        self.events = []
        self._stop_all_movement = Mock(side_effect=lambda: self.events.append('release'))
        self.info_set = Mock()
        self.log_warning = Mock()
        self.log_info = Mock()
        self.notification = Mock(side_effect=lambda msg, **kw: self.events.append(msg))
        self.find_one = Mock(return_value=None)
        self.in_playable_world = Mock(return_value=True)
        self.is_main_quest_tracked = Mock(return_value=True)
        self.read_quest_hud = Mock(return_value=(self._last_objective, 19, None))
        self.find_minimap_quest_marker = Mock(return_value=None)
        self.star = SimpleNamespace(center=lambda: (800, 500))
        self.find_world_quest_marker = Mock(return_value=self.star)
        self.height_of_screen = Mock(return_value=43)
        self._reset_stuck_tracking = Mock()
        self._navigate_to_quest_objective = Mock(side_effect=lambda *args: self.send_key_down('w'))
        self._try_interact_f = Mock(side_effect=lambda _: self.send_key('f'))

    def observe(self, count):
        for i in range(count):
            self._observe_player(1000 + i)
            if self._manual_wait is None:
                break


class TestQuestHandover(unittest.TestCase):
    def test_visible_star_elapsed_time_and_one_bad_read_do_not_resume(self):
        q = Quest()
        q._wait_for_player('stalled', 19)
        q._wait_for_player('marker')
        q.observe(7)
        q.read_quest_hud.return_value = ('New objective', 4, None)
        q.observe(1)
        q.read_quest_hud.return_value = (q._last_objective, 19, None)
        q.observe(5)
        q._stop_all_movement.assert_called_once()
        q.notification.assert_called_once()
        q._navigate_to_quest_objective.assert_not_called()
        q._try_interact_f.assert_not_called()
        self.assertEqual(q.events[0], 'release')
        self.assertEqual(len(q.events), 2)

    def test_stable_progress_notifies_once_after_first_input_per_episode(self):
        q = Quest()
        for index, distance in enumerate((19, 12), 1):
            q._wait_for_player('stalled', distance)
            q.read_quest_hud.return_value = (q._last_objective, distance - 4, None)
            q.observe(2)
            self.assertIsNotNone(q._manual_wait)
            q.observe(1)
            self.assertIsNone(q._manual_wait)
            self.assertEqual(q.events[-2:], ['w', 'Automatic control restored. Main quest continues.'])
            q.send_key('e')
            q.send_key_down('a')
            self.assertEqual(q.notification.call_count, index * 2)
            for call in q.notification.call_args_list:
                self.assertTrue(call.kwargs['tray'])
                self.assertTrue(call.kwargs['screenshot'])
                self.assertFalse(call.kwargs['error'])

    def test_marker_must_return_consistently_then_actually_move(self):
        q = Quest()
        q._wait_for_player('marker')
        q.observe(2)
        q.find_world_quest_marker.return_value = None
        q.observe(1)
        q.find_world_quest_marker.return_value = q.star
        q.observe(2)
        q._navigate_to_quest_objective.assert_not_called()
        q._navigate_to_quest_objective.side_effect = None
        q.observe(1)
        q.notification.assert_called_once()
        self.assertIsNotNone(q._manual_wait)
        q._navigate_to_quest_objective.side_effect = lambda *args: q.send_key('a')
        q.observe(1)
        self.assertEqual(q.notification.call_count, 2)

    def test_no_recovery_on_stop_pause_or_loss_of_ownership(self):
        for attr in ('enabled', 'paused', 'executor.paused', 'executor.current_task'):
            with self.subTest(attr=attr):
                q = Quest()
                q._wait_for_player('marker')
                q.observe(2)
                setattr(q.executor if '.' in attr else q, attr.split('.')[-1], attr.endswith('paused'))
                q.observe(5)
                q.notification.assert_called_once()
                q._navigate_to_quest_objective.assert_not_called()
                self.assertIsNotNone(q._manual_wait)

    def test_screen_requires_playable_quest_and_successful_interaction(self):
        q = Quest()
        q._wait_for_player('screen')
        q.in_playable_world.return_value = False
        q.observe(4)
        q.in_playable_world.return_value = True
        q.read_quest_hud.return_value = ('Talk to Lily', None, None)
        q.find_one.side_effect = lambda name, **kw: name.startswith('pick_up_f')
        q.sent = False
        q.observe(3)
        q.notification.assert_called_once()
        q.sent = True
        q.observe(1)
        self.assertEqual(q.events[-2], 'f')
        self.assertEqual(q.notification.call_count, 2)
