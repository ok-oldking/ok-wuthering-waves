import unittest
from unittest.mock import Mock, patch

import numpy as np

from src.task.quest_combat import SoloQuestCombat, enemy_bar_x
from src.task.quest_enemy import marked_enemy
from ok import Box
from tests.TestQuestHandover import Quest


class Solo(SoloQuestCombat, Quest):
    def __init__(self):
        super().__init__()
        self.config = {'Auto Combat': True}
        self.frame = np.zeros((1080, 1920, 3), np.uint8)
        self.in_team_and_world = Mock(return_value=False)
        self.is_solo_trial_playable = Mock(return_value=True)
        self.find_skip = Mock(return_value=None)
        self._solo_lock_visible = Mock(return_value=False)
        self.check_health_bar = Mock(return_value=True)
        self.has_target = Mock(return_value=False)
        self.ocr_lv_text = Mock(return_value=[])
        self._read_quest_hud_cached = Mock(return_value=('击败残象', 14, None))
        self.click = Mock(return_value=True)
        self.middle_click = Mock(side_effect=lambda: self.events.append('lock') or True)
        self.target_enemy = Mock()
        self.f_break = Mock(return_value=False)
        self.next_frame = Mock()
        self.send_key = Mock()
        self.get_liberation_key = lambda: 'r'
        self.get_resonance_key = lambda: 'e'
        self.get_echo_key = lambda: 'q'
        self._wait_for_player('stalled', 7)


class TestQuestCombat(unittest.TestCase):
    def setUp(self):
        self.idle = self.enterContext(patch('src.task.quest_combat.player_idle', return_value=True))
        self.q = Solo()

    def test_wait_passive_until_idle_confirmed_then_notify_once_after_lock(self):
        q = self.q
        q._run_solo_trial_combat = Mock()
        q.observe(2)
        self.idle.return_value = False
        q.observe(2)
        self.idle.return_value = True
        q.observe(2)
        q.middle_click.assert_not_called()
        q.observe(1)
        q.has_target.assert_not_called()
        q._navigate_to_quest_objective.assert_not_called()
        q._run_solo_trial_combat.assert_called_once_with(lock_attempted=True)
        self.assertEqual(q.events[-2:], ['lock', 'Automatic control restored. Main quest continues.'])
        self.assertEqual(q.notification.call_count, 2)

    def test_failed_input_pause_and_stop_do_not_resume(self):
        q = self.q
        q.middle_click.side_effect = None
        q.middle_click.return_value = False
        q.observe(3)
        q.paused = True
        q.observe(3)
        q.paused, q.enabled = False, False
        q.observe(3)
        q.middle_click.assert_called_once()
        q.notification.assert_called_once()
        self.assertIsNotNone(q._manual_wait)

    def test_split_bar_or_level_with_fight_objective_without_lock(self):
        q = self.q
        q.check_health_bar.return_value = False
        q._solo_navigating = True
        self.assertFalse(q.in_combat())
        q.frame[13:18, 1020:1111] = (60, 75, 207)
        q.frame[13:18, 1050:1080] = 0
        self.assertAlmostEqual(enemy_bar_x(q.frame), .555, places=2)
        self.assertTrue(q.in_combat())
        q.frame[:] = 0
        q.ocr_lv_text.return_value = ['Lv.89']
        self.assertTrue(q.in_combat())
        q._read_quest_hud_cached.return_value = ('Explore', 14, None)
        self.assertFalse(q.in_combat())
        q.config['Auto Combat'] = False
        q.check_health_bar.return_value = True
        self.assertFalse(q.in_combat())

    def test_lock_approach_attack_and_skills_across_hidden_hud(self):
        q = self.q
        q._manual_wait = None
        q._solo_skill_ready = Mock(return_value=True)
        q.is_solo_trial_playable.side_effect = [True, False, False] + [True]*6
        q.find_skip.side_effect = [False]*9 + [True]
        q.target_enemy.side_effect = lambda **kw: setattr(q._solo_lock_visible, 'return_value', True)
        q._read_quest_hud_cached.side_effect = [('Defeat TDs', 14, None)] + [('Defeat TDs', 3, None)]*5
        q._run_solo_trial_combat()
        q.target_enemy.assert_called_once_with(wait=False)
        self.assertEqual([c.args[0] for c in q.send_key.call_args_list], ['w','e','q','r'])
        self.assertEqual(q.click.call_count, 2)

    def test_death_yields_once_without_attack(self):
        q = self.q
        q._manual_wait = None
        q.find_one.side_effect = lambda name, **kw: name.startswith('revive')
        q._run_solo_trial_combat()
        self.assertEqual(q._manual_wait.reason, 'combat')
        q.click.assert_not_called()
        q.send_key.assert_not_called()

    def test_short_loss_reacquires_then_sustained_loss_returns_without_navigation(self):
        q = self.q
        q._manual_wait = None
        q._solo_lock_visible.side_effect = lambda: q.next_frame.call_count in (1, 4)
        q.check_health_bar.return_value = False
        q._read_quest_hud_cached.return_value = ('探索这片区域', None, None)
        q._solo_skill_ready = Mock(return_value=False)
        clock = [0.]

        def advance():
            clock[0] += .75

        q.next_frame.side_effect = advance
        with patch('src.task.quest_combat.time') as timer:
            timer.monotonic.side_effect = lambda: clock[0]
            q._run_solo_trial_combat(max_duration=10)
        self.assertEqual(q.click.call_count, 2)
        self.assertLess(clock[0], 10)
        q._navigate_to_quest_objective.assert_not_called()
        q.target_enemy.assert_not_called()
        self.assertIsNone(q._manual_wait)

    def test_dim_bar_needs_aligned_star_and_nearby_fight(self):
        q = self.q
        q.frame = np.zeros((520, 925, 3), np.uint8)
        q.frame[6:9, 492:535] = (85, 83, 170)
        q.world_marker_candidates = Mock(return_value=[(116, Box(491, 61, 16, 15))])
        self.assertTrue(marked_enemy(q, ('击败残象', 21, None)))
        self.assertFalse(marked_enemy(q, ('探索这片区域', 21, None)))
        self.assertFalse(marked_enemy(q, ('Defeat enemies', 60, None)))
        q.world_marker_candidates.return_value = [(116, Box(452, 61, 16, 15))]
        self.assertFalse(marked_enemy(q, ('击败残象', 21, None)))
