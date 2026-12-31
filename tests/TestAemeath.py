import unittest
from unittest.mock import Mock

from src.char.Aemeath import Aemeath
from src.char.BaseChar import BaseChar, CharType
from src.char.ShoreKeeper import ShoreKeeper


class TestAemeathRotation(unittest.TestCase):
    def run_turn(self, *teammates, intro):
        task = Mock()
        aemeath = Aemeath(task, 0)
        task.chars = [aemeath, *teammates]
        aemeath.has_intro = intro
        aemeath.has_long_action = Mock(return_value=False)
        task.find_one.side_effect = lambda template, **kwargs: template == 'aemeath_e1'
        task.time_elapsed_accounting_for_freeze.side_effect = [0, 13]
        actions = Mock()
        for name in ('continues_normal_attack', 'click_liberation', 'click_resonance',
                     'click_echo', 'switch_next_char'):
            setattr(aemeath, name, getattr(actions, name))
        actions.click_liberation.return_value = False
        actions.click_resonance.return_value = (True, None)

        aemeath.do_perform()

        self.assertFalse(aemeath.must_cast_lib2_this_turn)
        return [name for name, _, _ in actions.mock_calls]

    def test_lone_healer_allows_enhanced_resonance_before_switch(self):
        healer = ShoreKeeper(None, 1, char_type=CharType.HEALER)
        rotation = ['click_liberation', 'click_resonance', 'click_echo', 'click_liberation', 'switch_next_char']
        for intro in (False, True):
            with self.subTest(intro=intro):
                expected = ['continues_normal_attack'] + rotation if intro else rotation
                self.assertEqual(self.run_turn(healer, intro=intro), expected)

    def test_sub_dps_teams_still_wait_for_full_buffs(self):
        sub_dps = BaseChar(None, 1, char_type=CharType.SUB_DPS)
        healer = ShoreKeeper(None, 2, char_type=CharType.HEALER)
        for intro in (False, True):
            with self.subTest(intro=intro):
                self.assertEqual(self.run_turn(sub_dps, intro=intro), ['switch_next_char'])
                self.assertEqual(self.run_turn(sub_dps, healer, intro=intro), ['switch_next_char'])
