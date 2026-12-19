"""Deterministic selector/handoff regression tests for PR #1935.

Run from the repository root: python -m unittest discover -s tests -p test_dynamic_rotation.py -v
Only UI observations and elapsed time are simulated; the real character priority
methods, shared handoff policy and BaseCombatTask selector are exercised.
"""
import unittest
from unittest.mock import patch

from src.char.BaseChar import CharType, SwitchPriority
from src.char.Baizhi import Baizhi
from src.char.Calcharo import Calcharo
from src.char.Rebecca import Rebecca
from src.task.BaseCombatTask import BaseCombatTask


class SelectorTask(BaseCombatTask):
    """No game window, OCR, input injection or wall-clock delays."""

    def __init__(self):
        self.chars = []
        self.now = 100.0
        self.use_liberation = True
        self.support_chain_without_intro = 0
        self.current = None
        self.portrait_ready = {}

    @property
    def in_liberation(self):
        return False

    def time_elapsed_accounting_for_freeze(self, start, intro_motion_freeze=False):
        return 10000 if start < 0 else self.now - start

    def in_team(self):
        return True, self.current.index, len(self.chars)

    def get_current_con(self):
        return 0.4

    def update_lib_portrait_icon(self):
        for char in self.chars:
            if char is not self.current:
                char._liberation_available = self.portrait_ready[char.index]


def make_team(active_type):
    task = SelectorTask()
    calcharo = Calcharo(task, 0, char_name='char_calcharo', char_type=CharType.MAIN_DPS)
    rebecca = Rebecca(task, 1, char_name='char_rebecca', char_type=CharType.SUB_DPS)
    healer = Baizhi(task, 2, char_name='char_baizhi', char_type=CharType.HEALER)
    task.chars = [calcharo, rebecca, healer]
    actor, teammate = ((calcharo, rebecca) if active_type is Calcharo else (rebecca, calcharo))
    task.current = actor
    actor.is_current_char = True
    actor.last_perform = 97.0
    actor.last_switch_in_time = 97.0
    actor.current_con = 0.4
    for char in (teammate, healer):
        char.last_switch_time = 80.0
        char.last_switch_in_time = 70.0
        char.last_buff_time = 99.0
    # Healer has an active but shorter remaining buff than the sub-DPS.
    healer.last_buff_time = 75.0
    task.portrait_ready = {0: False, 1: False, 2: False}
    return task, actor, teammate, healer


class TestDynamicRotation(unittest.TestCase):
    def check_case(self, active_type, scenario):
        task, actor, teammate, healer = make_team(active_type)
        task.portrait_ready[teammate.index] = scenario not in ('skill cooldown', 'cooldown + healer renewal')
        if scenario == 'switch cooldown':
            teammate.last_switch_time = 99.5
        if scenario in ('healer renewal', 'cooldown + healer renewal'):
            healer.last_buff_time = 60.0
        if scenario == 'own liberation ready':
            own_r_ready = True
        else:
            own_r_ready = False
        task.update_lib_portrait_icon()
        with patch.object(actor, 'liberation_available', return_value=own_r_ready), \
                patch.object(actor, 'resonance_available', return_value=False), \
                patch('time.monotonic', return_value=100.0):
            expected_early = scenario == 'ready teammate'
            expected_target = (teammate if scenario in ('ready teammate', 'own liberation ready')
                               else healer if scenario in ('switch cooldown', 'healer renewal', 'cooldown + healer renewal')
                               or active_type is Calcharo else teammate)
            expected_priority = (SwitchPriority.HIGH + 5 if scenario in
                                 ('ready teammate', 'own liberation ready') else SwitchPriority.NORMAL)
            priority = teammate.get_switch_priority(current_char=actor, has_intro=False)
            early = actor._ready_teammate_for_handoff()
            selected = task._choose_switch_target(actor, False)
            # An ordinary switch at the end of a visit is distinct from an early handoff.
            expected_sequence = f'{actor.name} -> {expected_target.name}' if expected_early else f'{actor.name} (stay)'
            actual_sequence = f'{actor.name} -> {selected.name}' if early else f'{actor.name} (stay)'
            # A control using the unchanged base priority isolates the priority boost.
            with patch.object(teammate, 'get_switch_priority', return_value=SwitchPriority.NORMAL):
                baseline_target = task._choose_switch_target(actor, False)
            print(f'{actor.name} | {scenario} | expected: {expected_sequence} | '
                  f'actual: {actual_sequence} | normal selector expected: {expected_target.name} | '
                  f'actual: {selected.name} | base-priority control: {baseline_target.name} | '
                  f'priority: {int(priority)}', flush=True)
            self.assertEqual(priority, expected_priority)
            self.assertEqual(early, expected_early)
            self.assertIs(selected, expected_target)
            self.assertEqual(actual_sequence, expected_sequence)
            if scenario in ('healer renewal', 'cooldown + healer renewal'):
                self.assertIs(baseline_target, healer)
                intro_target = task._choose_switch_target(actor, True)
                print(f'{actor.name} | {scenario} | full-concerto selector: '
                      f'expected {healer.name}, actual {intro_target.name}', flush=True)
                self.assertIs(intro_target, healer)

    def test_calcharo_handoff(self):
        for scenario in ('skill cooldown', 'switch cooldown', 'healer renewal',
                         'cooldown + healer renewal', 'ready teammate', 'own liberation ready'):
            with self.subTest(scenario=scenario):
                self.check_case(Calcharo, scenario)

    def test_rebecca_handoff(self):
        for scenario in ('skill cooldown', 'switch cooldown', 'healer renewal',
                         'cooldown + healer renewal', 'ready teammate', 'own liberation ready'):
            with self.subTest(scenario=scenario):
                self.check_case(Rebecca, scenario)


if __name__ == '__main__':
    unittest.main()
