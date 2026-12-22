"""PR #1935 regression: quickswap return window must respect healer renewal.

Place alongside the existing tests/test_dynamic_rotation.py and run:
    python -m unittest discover -s tests -p 'test_calcharo_return.py' -v
"""
import unittest
from unittest.mock import patch

from src.char.BaseChar import SwitchPriority
from src.char.Rebecca import Rebecca
from test_dynamic_rotation import make_team


class TestCalcharoReturn(unittest.TestCase):
    def test_return_window(self):
        cases = (
            # elapsed, healer state, expected priority, selected target
            (1.5, 'expired', SwitchPriority.NORMAL, 'healer'),
            (2.99, 'expired', SwitchPriority.NORMAL, 'healer'),
            (3.0, 'expired', SwitchPriority.NORMAL, 'healer'),
            (3.01, 'expired', SwitchPriority.NORMAL, 'healer'),
            (1.5, 'active', SwitchPriority.HIGH + 10, 'calcharo'),
            (2.99, 'active', SwitchPriority.HIGH + 10, 'calcharo'),
            (3.0, 'active', SwitchPriority.HIGH + 5, 'calcharo'),
            (3.01, 'active', SwitchPriority.HIGH + 5, 'calcharo'),
            (1.5, 'switch cooldown', SwitchPriority.HIGH + 10, 'calcharo'),
            (1.5, 'healer lockout', SwitchPriority.HIGH + 10, 'calcharo'),
            (1.0, 'expired', SwitchPriority.NORMAL, 'healer'),
        )
        for elapsed, state, expected_priority, expected_name in cases:
            with self.subTest(elapsed=elapsed, healer=state):
                task, actor, calcharo, healer = make_team(Rebecca)
                task.now = 100.0 + elapsed
                calcharo.last_switch_time = 100.0
                calcharo._return_until = 100.0 + calcharo.RETURN_WINDOW
                task.portrait_ready[calcharo.index] = True
                healer.last_buff_time = 95.0 if state == 'active' else 60.0
                if state == 'switch cooldown':
                    healer.last_switch_time = task.now - 0.5
                if state == 'healer lockout':
                    healer.last_full_con_switch_time = task.now - 2.0
                task.update_lib_portrait_icon()
                expected = healer if expected_name == 'healer' else calcharo
                with patch('time.monotonic', return_value=task.now):
                    priority = calcharo.get_switch_priority(current_char=actor)
                    selected = task._choose_switch_target(actor, False)
                    print(f'{elapsed:.2f}s | {state} | expected={expected.name} '
                          f'actual={selected.name} | priority={int(priority)}', flush=True)
                    self.assertEqual(priority, expected_priority)
                    self.assertIs(selected, expected)

    def test_return_respects_intro_and_low_con_target(self):
        task, actor, calcharo, healer = make_team(Rebecca)
        task.now = 101.5
        calcharo.last_switch_time = 100.0
        calcharo._return_until = 103.0
        task.portrait_ready[calcharo.index] = True
        healer.last_buff_time = 60.0
        task.update_lib_portrait_icon()
        with patch('time.monotonic', return_value=task.now):
            self.assertEqual(calcharo.get_switch_priority(actor, has_intro=True),
                             SwitchPriority.NORMAL)
            self.assertEqual(calcharo.get_switch_priority(actor, target_low_con=True),
                             SwitchPriority.NORMAL)
            self.assertIs(task._choose_switch_target(actor, True), healer)


if __name__ == '__main__':
    unittest.main()
