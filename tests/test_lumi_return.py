"""PR #1935: exercise the real selector across Lumi's return deadline."""
import unittest
from unittest.mock import patch

from src.char.BaseChar import CharType, SwitchPriority
from src.char.Baizhi import Baizhi
from src.char.Calcharo import Calcharo
from src.char.Lingyang import Lingyang
from src.char.Lumi import Lumi
from src.char.Rebecca import Rebecca
from src.char.Youhu import Youhu
from test_dynamic_rotation import SelectorTask


class TestLumiReturn(unittest.TestCase):
    def make_team(self, actor_type=Rebecca):
        task = SelectorTask()
        role = CharType.MAIN_DPS if actor_type in (Calcharo, Lingyang) else CharType.SUB_DPS
        if actor_type is Youhu:
            role = CharType.HEALER
        actor = actor_type(task, 0, char_type=role)
        lumi = Lumi(task, 1, char_type=CharType.SUB_DPS)
        healer = Baizhi(task, 2, char_type=CharType.HEALER)
        task.chars = [actor, lumi, healer]
        task.current = actor
        actor.is_current_char = True
        task.portrait_ready = {0: False, 1: False, 2: False}
        for char in task.chars:
            char.last_buff_time = 99.0
            char.last_switch_time = 80.0
            char.last_switch_in_time = 70.0
        healer.last_switch_in_time = 60.0
        lumi.last_switch_time = 100.0
        lumi._return_until = 100.0 + lumi.RETURN_WINDOW
        return task, actor, lumi, healer

    def check_selection(self, task, actor, lumi, expected, priority,
                        has_intro=False, target_low_con=False):
        with patch('time.monotonic', return_value=task.now):
            actual_priority = lumi.get_switch_priority(actor, has_intro, target_low_con)
            selected = task._choose_switch_target(actor, has_intro, target_low_con=target_low_con)
            print(f'{actor.name} | {task.now - 100:.2f}s | intro={has_intro} '
                  f'low_con={target_low_con} | expected={expected.name} '
                  f'actual={selected.name} | priority={actual_priority}', flush=True)
            self.assertEqual(actual_priority, priority)
            self.assertIs(selected, expected)
            if priority == SwitchPriority.NORMAL:
                with patch.object(lumi, 'get_switch_priority', return_value=SwitchPriority.NORMAL):
                    self.assertIs(task._choose_switch_target(actor, has_intro,
                                                           target_low_con=target_low_con), expected)

    def test_healer_renewal_across_deadline(self):
        for actor_type in (Calcharo, Lingyang, Rebecca, Youhu):
            for elapsed in (1.5, 2.99, 3.0, 3.01):
                with self.subTest(actor=actor_type.__name__, elapsed=elapsed):
                    task, actor, lumi, healer = self.make_team(actor_type)
                    task.now = 100.0 + elapsed
                    healer.last_buff_time = 60.0
                    self.check_selection(task, actor, lumi, healer, SwitchPriority.NORMAL)

    def test_normal_return_and_unavailable_healer(self):
        for elapsed, state, boost in ((1.0, 'active', False), (1.5, 'active', True),
                                      (2.99, 'active', True), (3.0, 'active', False),
                                      (3.01, 'active', False), (1.5, 'cooldown', True),
                                      (1.5, 'lockout', True), (1.5, 'recent', True)):
            with self.subTest(elapsed=elapsed, state=state):
                task, actor, lumi, healer = self.make_team()
                task.now = 100.0 + elapsed
                if state != 'active':
                    healer.last_buff_time = 60.0
                if state == 'cooldown':
                    healer.last_switch_time = task.now - 0.5
                elif state == 'lockout':
                    healer.last_full_con_switch_time = task.now - 2.0
                elif state == 'recent':
                    healer.last_switch_in_time = task.now - 2.0
                self.check_selection(task, actor, lumi, lumi if boost else healer,
                                     SwitchPriority.HIGH if boost else SwitchPriority.NORMAL)

    def test_low_concerto_request_across_deadline(self):
        # The current common selector forwards the flag but does not sort by
        # numeric concerto. With both buffs active, its normal role policy
        # selects the low-concerto main DPS, not the returning sub-DPS.
        for elapsed in (2.99, 3.0, 3.01):
            with self.subTest(elapsed=elapsed):
                task, _, lumi, healer = self.make_team(Lingyang)
                main = task.chars[0]
                main.is_current_char = False
                healer.is_current_char = True
                task.current = healer
                main.current_con = 0.1
                lumi.current_con = 0.8
                task.now = 100.0 + elapsed
                self.check_selection(task, healer, lumi, main, SwitchPriority.NORMAL,
                                     target_low_con=True)
                # Same team and clock, with only the request flag changed.
                boost = elapsed < lumi.RETURN_WINDOW
                self.check_selection(task, healer, lumi, lumi if boost else main,
                                     SwitchPriority.HIGH if boost else SwitchPriority.NORMAL)

    def test_intro_across_deadline(self):
        for elapsed in (2.99, 3.0, 3.01):
            with self.subTest(elapsed=elapsed):
                task, actor, lumi, healer = self.make_team()
                task.now = 100.0 + elapsed
                healer.last_buff_time = 60.0
                self.check_selection(task, actor, lumi, healer, SwitchPriority.NORMAL, has_intro=True)


if __name__ == '__main__':
    unittest.main()
