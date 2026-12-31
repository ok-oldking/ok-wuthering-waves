import ast
import unittest
from pathlib import Path
from unittest.mock import Mock

from ok.task.exceptions import TaskDisabledException, WaitFailedException
from src.task.DomainTask import DomainTask


class TestDomainRecoveryLoop(unittest.TestCase):
    def setUp(self):
        module = ast.parse(Path("src/task/DomainTask.py").read_text(encoding="utf-8"))
        class_node = next(
            node for node in module.body
            if isinstance(node, ast.ClassDef) and node.name == "DomainTask"
        )
        self.method_node = next(
            node for node in class_node.body
            if isinstance(node, ast.FunctionDef) and node.name == "farm_domain_with_recovery_loop"
        )

    def test_method_has_retry_parameter_with_default(self):
        args = self.method_node.args.args
        self.assertEqual(args[-1].arg, "max_recovery_retries")
        self.assertEqual(len(self.method_node.args.defaults), 1)
        default_value = self.method_node.args.defaults[0]
        self.assertIsInstance(default_value, ast.Constant)
        self.assertEqual(default_value.value, 3)

    def test_method_increments_retries(self):
        has_increment = any(
            isinstance(node, ast.AugAssign)
            and isinstance(node.target, ast.Name)
            and node.target.id == "recovery_retries"
            and isinstance(node.op, ast.Add)
            and isinstance(node.value, ast.Constant)
            and node.value.value == 1
            for node in ast.walk(self.method_node)
        )
        self.assertTrue(has_increment)

    def test_method_stops_when_retry_budget_exceeded(self):
        has_retry_guard = any(
            isinstance(node, ast.Compare)
            and isinstance(node.left, ast.Name)
            and node.left.id == "recovery_retries"
            and any(isinstance(op, ast.GtE) for op in node.ops)
            and any(
                isinstance(comp, ast.Name) and comp.id == "max_recovery_retries"
                for comp in node.comparators
            )
            for node in ast.walk(self.method_node)
        )
        self.assertTrue(has_retry_guard)

        has_make_sure_in_world_call = any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "self"
            and node.func.attr == "make_sure_in_world"
            for node in ast.walk(self.method_node)
        )
        self.assertTrue(has_make_sure_in_world_call)

    def test_loop_unpacks_must_use_from_farm_in_domain(self):
        has_unpack = any(
            isinstance(node, ast.Assign)
            and len(node.targets) == 1
            and isinstance(node.targets[0], ast.Tuple)
            and len(node.targets[0].elts) == 2
            and {elt.id for elt in node.targets[0].elts if isinstance(elt, ast.Name)} == {"finished", "must_use"}
            and isinstance(node.value, ast.Call)
            and isinstance(node.value.func, ast.Attribute)
            and node.value.func.attr == "farm_in_domain"
            for node in ast.walk(self.method_node)
        )
        self.assertTrue(has_unpack)


class TestUnreachedTreasure(unittest.TestCase):
    """A missing chest used to end the whole daily run with WaitFailedException (#1668)."""

    def setUp(self):
        self.task = DomainTask.__new__(DomainTask)
        self.task.stamina_once = 40
        self.task.realm_entry_at_heal_point = False
        for name in ('info_incr', 'pick_f', 'combat_once', 'sleep', 'use_stamina', 'screenshot',
                     'revive_action', 'make_sure_in_world'):
            setattr(self.task, name, Mock())
        self.task.walk_until_f = Mock(return_value=True)
        self.task.find_one = Mock(return_value=None)
        self.task.walk_to_treasure = Mock(side_effect=WaitFailedException())

    def test_two_walk_timeouts_after_a_claim_preserve_the_remaining_amount(self):
        del self.task.walk_to_treasure  # Exercise the real fallback instead of raising from a mock.
        self.task.log_info = Mock()
        self.task.tr = str
        self.task.walk_to_box = Mock(side_effect=[True, False, False])
        self.task.use_stamina.return_value = (True, 80)
        self.task.rechallenge_domain = Mock()

        self.assertEqual((False, 80), self.task.farm_in_domain(must_use=160))

        self.assertEqual(3, self.task.walk_to_box.call_count)
        self.task.use_stamina.assert_called_once()
        self.task.rechallenge_domain.assert_called_once()
        self.task.make_sure_in_world.assert_called_once()

    def test_timeout_during_claim_does_not_retry_the_domain(self):
        self.task.open_F2_book_and_get_stamina = Mock(return_value=(240, 0, 240))
        self.task.walk_to_treasure.side_effect = None
        self.task.use_stamina.side_effect = WaitFailedException()
        teleport = Mock()

        with self.assertRaises(WaitFailedException):
            self.task.farm_domain_with_recovery_loop(80, teleport)

        teleport.assert_called_once()
        self.task.use_stamina.assert_called_once()
        self.task.make_sure_in_world.assert_not_called()

    def test_living_team_leaves_and_retries_without_claiming(self):
        self.assertEqual((False, 80), self.task.farm_in_domain(must_use=80))
        self.task.make_sure_in_world.assert_called_once()
        self.task.revive_action.assert_not_called()
        self.task.use_stamina.assert_not_called()
        self.assertFalse(self.task.realm_entry_at_heal_point)

    def test_late_revive_popup_uses_the_death_recovery(self):
        self.task.find_one.return_value = object()
        self.assertEqual((False, 80), self.task.farm_in_domain(must_use=80))
        self.task.revive_action.assert_called_once()
        self.assertTrue(self.task.realm_entry_at_heal_point)

    def test_cancellation_still_propagates(self):
        self.task.walk_to_treasure.side_effect = TaskDisabledException()
        with self.assertRaises(TaskDisabledException):
            self.task.farm_in_domain()
        self.task.make_sure_in_world.assert_not_called()

    def test_recovery_loop_stops_after_the_retry_limit(self):
        self.task.open_F2_book_and_get_stamina = Mock(return_value=(240, 0, 240))
        self.task.log_info = Mock()
        self.task.tr = Mock(side_effect=lambda text: text)
        teleport = Mock()
        self.task.farm_domain_with_recovery_loop(80, teleport)
        self.assertEqual(3, teleport.call_count)
        self.task.use_stamina.assert_not_called()


if __name__ == "__main__":
    unittest.main()
