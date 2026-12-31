import unittest
from unittest.mock import Mock, patch

from ok import Box
from src.task.quest_form import SoloFormCombat
from tests.TestQuestCombat import Solo


class Transformed(SoloFormCombat, Solo):
    pass


class TestQuestForm(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch('src.task.quest_combat.player_idle', return_value=True))
        q = self.q = Transformed()
        q.check_health_bar.return_value = False
        q.box_of_screen = Mock()
        q.width_of_screen = lambda v: round(v * 1920)
        q.height_of_screen = lambda v: round(v * 1080)
        q.ocr = Mock(return_value=[Box(1794, 992, 40, 24, name='结束')])
        q._read_quest_hud_cached.return_value = ('击败眼前的残象 | 点击放弃', None, None)

    def test_occluded_enemy_no_keycap_keeps_basic_attacks_until_story(self):
        q = self.q
        q._manual_wait = None
        q.find_skip.side_effect = [None] * 4 + [True]
        q._run_solo_trial_combat(lock_attempted=True)
        self.assertGreaterEqual(q.click.call_count, 3)
        q.send_key.assert_not_called()
        q._navigate_to_quest_objective.assert_not_called()
        self.assertIsNone(q._manual_wait)

    def test_recovery_only_on_confirmed_combat_and_input(self):
        q = self.q
        q._run_solo_trial_combat = Mock()
        q.observe(2)
        q.middle_click.assert_not_called()
        q.observe(1)
        self.assertEqual(q.events[-2:], ['lock', 'Automatic control restored. Main quest continues.'])
        q._run_solo_trial_combat.assert_called_once()

    def test_unrelated_end_text_and_post_combat_hud_do_not_trigger(self):
        q = self.q
        q.ocr.return_value = [Box(1500, 992, 40, 24, name='结束')]
        self.assertFalse(q._in_solo_combat(passive=True))
        q.ocr.return_value = [Box(1794, 992, 40, 24, name='End')]
        self.assertTrue(q._in_solo_combat(passive=True))
        q._read_quest_hud_cached.return_value = ('前往花房', 15, None)
        self.assertFalse(q._in_solo_combat(passive=True))
