import ast
import time
import unittest
from pathlib import Path
from unittest.mock import Mock


def _load_run_auto_combat():
    module = ast.parse(Path('src/task/AutoCombatTask.py').read_text(encoding='utf-8'))
    class_node = next(
        node for node in module.body
        if isinstance(node, ast.ClassDef) and node.name == 'AutoCombatTask'
    )
    method = next(
        node for node in class_node.body
        if isinstance(node, ast.FunctionDef) and node.name == 'run_auto_combat'
    )
    compiled = ast.fix_missing_locations(ast.Module(body=[
        ast.ClassDef(
            name='MethodOwner',
            bases=[],
            keywords=[],
            decorator_list=[],
            body=[method],
        )
    ], type_ignores=[]))
    namespace = {
        'time': time,
        'logger': Mock(),
        'CharDeadException': type('CharDeadException', (Exception,), {}),
        'NotInCombatException': type('NotInCombatException', (Exception,), {}),
    }
    exec(compile(compiled, '<test>', 'exec'), namespace)
    return namespace['MethodOwner']


class TestAutoCombatMissingChar(unittest.TestCase):
    def setUp(self):
        self.task = _load_run_auto_combat()()
        self.task.warm_up_char_features = Mock()
        self.task.scene = Mock()
        self.task.scene.in_team.return_value = True
        self.task.in_team_and_world = True
        self.task.config = {'Use Liberation': True}
        self.task.in_world = Mock(return_value=True)
        self.task.switch_healer = Mock()
        self.task.combat_end = Mock()
        self.task.sleep = Mock()
        self.task.reset_auto_combat = Mock()

    def test_missing_current_char_retries_instead_of_crashing(self):
        self.task.in_combat = Mock(side_effect=[True, True, False])
        self.task.get_current_char = Mock(return_value=None)

        self.assertTrue(self.task.run_auto_combat())

        self.assertEqual(self.task.sleep.call_count, 2)
        self.task.sleep.assert_called_with(0.1)
        self.task.reset_auto_combat.assert_not_called()
        self.task.combat_end.assert_called_once()

    def test_missing_current_char_does_not_disable_trigger_task(self):
        self.task.in_combat = Mock(side_effect=[True, False])
        self.task.get_current_char = Mock(return_value=None)

        self.assertTrue(self.task.run_auto_combat())

        self.task.get_current_char.assert_called_with(raise_exception=False)
        self.task.sleep.assert_called_once_with(0.1)
        self.task.combat_end.assert_called_once()


if __name__ == '__main__':
    unittest.main()
