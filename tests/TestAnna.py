import unittest
from pathlib import Path
from unittest.mock import Mock, call, patch

from ok import TaskDisabledException
from ok.test.TaskTestCase import TaskTestCase

from config import config
from src.Labels import Labels
from src.char.Anna import Anna
from src.char.BaseChar import CharType, Elements
from src.char.CharFactory import get_char_by_pos
from src.task.AutoCombatTask import AutoCombatTask


class TestAnna(TaskTestCase):
    task_class = AutoCombatTask
    config = {**config, 'template_matching': dict(config['template_matching'])}

    def test_trial_portrait_and_forte_states(self):
        for stage, pyre, phantom, eclipse in (
            ('start', False, False, False),
            ('pyre', True, False, False),
            ('phantom', False, True, False),
            ('eclipse', False, True, True),
            ('validation', False, True, True),
        ):
            with self.subTest(stage=stage):
                self.set_image(str(Path(__file__).resolve().parents[1] / 'ok_templates' / f'anna-{stage}.png'))
                anna = get_char_by_pos(self.task, self.task.get_box_by_name('box_char_1'), 0, None)
                self.assertIsInstance(anna, Anna)
                self.assertEqual((anna.char_type, anna.ring_index, anna.buff_time),
                                 (CharType.SUB_DPS, Elements.FIRE, 16))
                for slot in (2, 3):
                    box = self.task.get_box_by_name(f'box_char_{slot}')
                    self.assertFalse(self.task.find_one(Labels.char_anna, box=box, threshold=0.6))
                self.assertEqual(anna.pyre_ready(), pyre)
                self.assertEqual(anna.in_phantom(), phantom)
                self.assertEqual(anna.eclipse_ready(), eclipse)


class TestAnnaRotation(unittest.TestCase):
    def setUp(self):
        self.anna = anna = Anna(Mock(), 0)
        self.actions = actions = Mock()
        for name in ('click_echo', 'click_liberation', 'click_resonance', 'send_resonance_key',
                     'continues_click_until', 'continues_normal_attack', 'switch_next_char', 'sleep'):
            setattr(anna, name, getattr(actions, name))
        anna.in_phantom = Mock(return_value=False)
        anna.resonance_available = Mock(return_value=True)
        anna.get_current_con = Mock(return_value=0.45)
        anna.pyre_ready = Mock(return_value=False)
        anna.eclipse_ready = Mock(return_value=False)
        anna.time_elapsed_accounting_for_freeze = Mock(return_value=0)

    def test_intro_without_liberation_builds_both_gauges_and_tops_up_concerto(self):
        anna = self.anna
        anna.has_intro = True
        anna.click_liberation.return_value = False
        anna.is_con_full = Mock(return_value=False)
        def build(ready, time_out):
            ready.return_value = True
            return True

        def press(post_sleep):
            anna.pyre_ready.return_value = False
            anna.eclipse_ready.return_value = False

        anna.continues_click_until.side_effect = build
        anna.send_resonance_key.side_effect = press
        anna.do_perform()
        self.assertEqual(self.actions.mock_calls[:3], [
            call.continues_normal_attack(1.2), call.click_echo(time_out=0),
            call.click_liberation(wait_if_cd_ready=0, click_f=False)])
        self.assertEqual(anna.continues_click_until.call_args_list,
                         [call(anna.pyre_ready, time_out=7), call(anna.eclipse_ready, time_out=6)])
        self.assertEqual(anna.send_resonance_key.call_count, 3)
        anna.click_resonance.assert_called_once()
        self.assertEqual(self.actions.mock_calls[-2:], [
            call.continues_normal_attack(4, until_con_full=True), call.switch_next_char()])

    def test_ready_finisher_skips_builders_and_retries_missed_input(self):
        anna = self.anna
        anna.eclipse_ready.side_effect = [True, True, True, True, True, False]
        anna.is_con_full = Mock(return_value=True)
        anna.do_perform()
        self.assertEqual(anna.send_resonance_key.call_count, 2)
        anna.click_resonance.assert_not_called()
        anna.continues_click_until.assert_not_called()
        anna.continues_normal_attack.assert_not_called()
        anna.switch_next_char.assert_called_once()

    def test_wait_for_last_concerto_after_finisher_but_stop_as_soon_as_full(self):
        anna = self.anna
        anna.enter_phantom = Mock(return_value=True)
        anna.eclipse_ready.return_value = True
        anna.cast_enhanced = Mock(return_value=True)
        del anna.continues_normal_attack  # Exercise the real basic attack loop.
        clock = 0

        def advance(seconds):
            nonlocal clock
            clock += seconds

        anna.sleep.side_effect = advance
        # 1.5 seconds locked in Eclipse, then 2.6 seconds of attacks.
        anna.is_con_full = Mock(side_effect=lambda: clock >= 4.1)
        with patch('src.char.BaseChar.time.time', side_effect=lambda: clock):
            anna.do_perform()
        self.assertGreaterEqual(clock, 4.1)
        self.assertLess(clock, 4.25)
        anna.switch_next_char.assert_called_once()

    def test_missing_forte_does_not_block_switch(self):
        self.anna.resonance_available.return_value = False
        self.anna.continues_click_until.return_value = False
        self.anna.do_perform()
        self.anna.send_resonance_key.assert_not_called()
        self.anna.switch_next_char.assert_called_once()

    def test_low_concerto_gets_extra_attacks_before_pyre(self):
        anna = self.anna
        anna.pyre_ready.return_value = True
        anna.send_resonance_key.side_effect = lambda **_: setattr(anna.pyre_ready, 'return_value', False)
        anna.get_current_con.side_effect = [0.21, 0.3, 0.41]

        def build(condition, time_out):
            self.assertGreater(time_out, 0)
            self.assertFalse(condition())
            self.assertTrue(condition())
            anna.send_resonance_key.assert_not_called()
            return True

        anna.continues_click_until.side_effect = build
        self.assertTrue(anna.enter_phantom())
        anna.continues_click_until.assert_called_once()
        anna.send_resonance_key.assert_called_once()

    def test_queued_transformation_waits_for_rose_instead_of_switching_out(self):
        anna = self.anna
        anna.pyre_ready.return_value = True
        anna.get_current_con.return_value = 0.2
        anna.continues_click_until.side_effect = lambda *a, **kw: setattr(anna.pyre_ready, 'return_value', False)
        self.assertTrue(anna.enter_phantom())
        anna.send_resonance_key.assert_not_called()
        anna.task.wait_until.assert_called_once_with(anna.in_phantom, time_out=1.5, pre_action=anna.check_combat)

    def test_unchanged_transform_icon_is_bounded(self):
        self.anna.pyre_ready.return_value = True
        self.anna.time_elapsed_accounting_for_freeze.side_effect = [0, 3]
        self.anna.do_perform()
        self.anna.send_resonance_key.assert_called_once()
        self.anna.switch_next_char.assert_called_once()

    def test_cancel_stops_before_switch(self):
        self.anna.pyre_ready.return_value = True
        self.anna.task.check_combat.side_effect = TaskDisabledException()
        with self.assertRaises(TaskDisabledException):
            self.anna.do_perform()
        self.anna.send_resonance_key.assert_not_called()
        self.anna.switch_next_char.assert_not_called()
