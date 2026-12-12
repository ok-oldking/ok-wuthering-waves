import ast
import unittest
from pathlib import Path
from unittest.mock import Mock

from src.task.BaseCombatTask import BaseCombatTask, CharRevivedException


class FakeBox:
    def __init__(self, name, x=0, y=0, width=10, height=10):
        self.name = name
        self.x = x
        self.y = y
        self.width = width
        self.height = height
        self.confidence = 1.0


class TestBaseCombatTask(unittest.TestCase):
    def setUp(self):
        module = ast.parse(Path("src/task/BaseCombatTask.py").read_text(encoding="utf-8"))
        class_node = next(
            node for node in module.body
            if isinstance(node, ast.ClassDef) and node.name == "BaseCombatTask"
        )
        self.method_node = next(
            (node for node in class_node.body
             if isinstance(node, ast.FunctionDef) and node.name == "get_revive_search_boss_name"),
            None,
        )
        self.revive_method_node = next(
            node for node in class_node.body
            if isinstance(node, ast.FunctionDef) and node.name == "revive_at_tower_and_heal"
        )
        self.travel_method_node = next(
            (node for node in class_node.body
             if isinstance(node, ast.FunctionDef) and node.name == "_travel_to_nearest_waypoint"),
            None,
        )

    def _build_method_owner(self):
        self.assertIsNotNone(self.method_node, "BaseCombatTask should define get_revive_search_boss_name")
        compiled = ast.fix_missing_locations(ast.Module(body=[
            ast.ClassDef(
                name="MethodOwner",
                bases=[],
                keywords=[],
                decorator_list=[],
                body=[self.method_node],
            )
        ], type_ignores=[]))
        namespace = {}
        exec(compile(compiled, "<test>", "exec"), namespace)
        return namespace["MethodOwner"]

    def _build_travel_owner(self):
        self.assertIsNotNone(self.travel_method_node, "BaseCombatTask should define _travel_to_nearest_waypoint")
        compiled = ast.fix_missing_locations(ast.Module(body=[
            ast.ClassDef(
                name="MethodOwner",
                bases=[],
                keywords=[],
                decorator_list=[],
                body=[self.travel_method_node],
            )
        ], type_ignores=[]))
        namespace = {}
        exec(compile(compiled, "<test>", "exec"), namespace)
        return namespace["MethodOwner"]

    def _make_travel_task(self):
        task = self._build_travel_owner()()
        task.sleep = Mock()
        task.width = 1920
        task.height = 1080
        task.box_of_screen = Mock(return_value=FakeBox("map"))
        task.tr = Mock(side_effect=lambda text: text)
        task.click = Mock()
        task.click_box = Mock()
        task.find_feature = Mock(return_value=[])
        task.wait_feature = Mock(return_value=None)
        task.wait_in_team_and_world = Mock()
        return task

    def test_revive_search_boss_name_matches_game_language(self):
        method_owner = self._build_method_owner()
        cases = {
            "zh_CN": "无冠者",
            "zh_TW": "無冠者",
            "en_US": "Crownless",
            "unknown_lang": "无冠者",
        }

        for lang, expected in cases.items():
            with self.subTest(lang=lang):
                task = method_owner()
                task.game_lang = lang
                self.assertEqual(task.get_revive_search_boss_name(), expected)

    def test_revive_flow_uses_language_aware_search_name(self):
        has_call = any(
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "self"
            and node.func.attr == "input_text"
            and len(node.args) == 1
            and isinstance(node.args[0], ast.Call)
            and isinstance(node.args[0].func, ast.Attribute)
            and isinstance(node.args[0].func.value, ast.Name)
            and node.args[0].func.value.id == "self"
            and node.args[0].func.attr == "get_revive_search_boss_name"
            for node in ast.walk(self.revive_method_node)
        )
        self.assertTrue(has_call)

    def test_travel_to_nearest_waypoint_waits_without_raising(self):
        self.assertIsNotNone(self.travel_method_node, "BaseCombatTask should define _travel_to_nearest_waypoint")
        waits = [
            node for node in ast.walk(self.travel_method_node)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and isinstance(node.func.value, ast.Name)
            and node.func.value.id == "self"
            and node.func.attr == "wait_feature"
        ]
        self.assertEqual(1, len(waits))
        keywords = {keyword.arg: keyword.value for keyword in waits[0].keywords}
        self.assertIn("raise_if_not_found", keywords)
        self.assertIsInstance(keywords["raise_if_not_found"], ast.Constant)
        self.assertFalse(keywords["raise_if_not_found"].value)

    def test_travel_tries_nearest_candidate_first(self):
        task = self._make_travel_task()
        far = FakeBox("map_way_point", 1700, 900)
        near = FakeBox("map_way_point", 940, 520)
        task.find_feature = Mock(side_effect=[[far, near], []])
        travel = FakeBox("gray_teleport", 1300, 900)
        task.wait_feature = Mock(return_value=travel)

        task._travel_to_nearest_waypoint()

        self.assertEqual(near, task.click.call_args_list[0].args[0])
        task.click_box.assert_called_once_with(travel, relative_x=1.5)
        task.wait_in_team_and_world.assert_called_once_with(time_out=120)

    def test_travel_skips_candidate_when_choice_list_is_shown(self):
        task = self._make_travel_task()
        overlap = FakeBox("map_way_point", 930, 500)
        other = FakeBox("map_way_point", 1000, 600)
        task.find_feature = Mock(side_effect=[[overlap, other], []])
        travel = FakeBox("gray_teleport", 1300, 900)
        task.wait_feature = Mock(side_effect=[None, travel])

        task._travel_to_nearest_waypoint()

        clicked = [call.args for call in task.click.call_args_list]
        self.assertEqual([(overlap,), (0.06, 0.5), (other,)], clicked)
        task.click_box.assert_called_once_with(travel, relative_x=1.5)

    def test_travel_raises_when_all_candidates_fail(self):
        task = self._make_travel_task()
        overlap = FakeBox("map_way_point", 930, 500)
        task.find_feature = Mock(side_effect=[[overlap], []])

        with self.assertRaises(RuntimeError):
            task._travel_to_nearest_waypoint()

        task.click_box.assert_not_called()


class TestCombatExit(unittest.TestCase):
    def test_only_a_persistent_revive_popup_interrupts_combat_cleanup(self):
        for matches, in_team, recovered in (([False], False, False), ([True], True, False),
                                            ([True, False], False, False), ([True, True], False, True)):
            with self.subTest(matches=matches, in_team=in_team):
                task = BaseCombatTask.__new__(BaseCombatTask)
                task.info = {}
                task.chars = []
                task.wait_combat = Mock(return_value=True)
                task.in_combat = Mock(side_effect=[True, False])
                task.get_current_char = Mock()
                task.switch_healer_enabled = Mock(return_value=False)
                task.find_one = Mock(side_effect=matches)
                task.in_team = Mock(return_value=(in_team, 0, 3))
                task.next_frame = Mock()
                task.raise_not_in_combat = Mock(side_effect=CharRevivedException)
                task.combat_end = Mock()
                task.wait_in_team_and_world = Mock()

                if recovered:
                    with self.assertRaises(CharRevivedException):
                        task.combat_once()
                    task.combat_end.assert_not_called()
                else:
                    self.assertTrue(task.combat_once())
                    task.raise_not_in_combat.assert_not_called()
                    task.combat_end.assert_called_once()
                self.assertEqual(len(matches) - 1, task.next_frame.call_count)
                task.find_one.assert_called_with('revive_confirm_hcenter_vcenter', threshold=0.8)


class TestRefreshCd(unittest.TestCase):
    def _make_task(self, ocr_side_effect):
        task = BaseCombatTask.__new__(BaseCombatTask)
        task.scene = Mock(cd_refreshed=False)
        task.cds = {}
        task.get_current_char = Mock(return_value=Mock(index=0))
        task.width_of_screen = Mock(side_effect=lambda x: x * 1920)
        task.height_of_screen = Mock(side_effect=lambda y: y * 1080)
        task.ocr = Mock(side_effect=ocr_side_effect)
        task.log_debug = Mock()
        return task

    def test_single_slot_boxes_do_not_trigger_extra_ocr(self):
        task = self._make_task([[
            FakeBox("1.7", x=1604, width=35),
            FakeBox("15.4", x=1690, width=54),
            FakeBox("20.5", x=1770, width=56),
        ]])

        task.refresh_cd()

        self.assertEqual(1, task.ocr.call_count)
        self.assertEqual(1.7, task.cds[0]["resonance"])
        self.assertEqual(15.4, task.cds[0]["echo"])
        self.assertEqual(20.5, task.cds[0]["liberation"])
        self.assertTrue(task.scene.cd_refreshed)

    def test_cross_boundary_eq_box_re_ocrs_slots_without_assigning_echo_cd_to_resonance(self):
        task = self._make_task([
            [FakeBox("15.8", x=1579, width=174)],
            [],
            [FakeBox("15.8", x=1689, width=57)],
            [],
        ])

        task.refresh_cd()

        self.assertEqual(0, task.cds[0]["resonance"])
        self.assertEqual(15.8, task.cds[0]["echo"])
        self.assertEqual(0, task.cds[0]["liberation"])
        self.assertEqual(4, task.ocr.call_count)

    def test_cross_boundary_qr_box_recovers_liberation_cd(self):
        task = self._make_task([
            [FakeBox("11.? 116.3", x=1688, width=158)],
            [],
            [FakeBox(":6.3", x=1780, width=52)],
        ])

        task.refresh_cd()

        self.assertEqual(0, task.cds[0]["resonance"])
        self.assertEqual(0, task.cds[0]["echo"])
        self.assertEqual(6.3, task.cds[0]["liberation"])
        self.assertEqual(3, task.ocr.call_count)


class TestRefreshCdDimFallback(unittest.TestCase):
    """CD 数字在暗态（约 137 灰度）时用降级阈值补读；亮态仍只走近白阈值。"""

    def _make_task(self, bright_results, dim_results):
        from src.task.BaseWWTask import isolate_white_text_to_black, isolate_dim_text_to_black

        task = BaseCombatTask.__new__(BaseCombatTask)
        task.scene = Mock(cd_refreshed=False)
        task.cds = {}
        task.get_current_char = Mock(return_value=Mock(index=0))
        task.width_of_screen = Mock(side_effect=lambda x: x * 1920)
        task.height_of_screen = Mock(side_effect=lambda y: y * 1080)
        task.log_debug = Mock()
        bright = list(bright_results)
        dim = list(dim_results)
        calls = []

        def fake_ocr(*args, **kwargs):
            processor = kwargs.get('frame_processor')
            calls.append(processor.__name__)
            if processor is isolate_white_text_to_black:
                return list(bright.pop(0)) if bright else []
            if processor is isolate_dim_text_to_black:
                return list(dim.pop(0)) if dim else []
            return []

        task.ocr = fake_ocr
        return task, calls

    def test_helper_falls_back_to_dim_when_near_white_is_empty(self):
        task, calls = self._make_task([[]], [[FakeBox('10.0', x=1604)]])

        texts = task._cd_ocr_text(0.82, 0.86, 0.97, 0.93)

        self.assertEqual(['isolate_white_text_to_black', 'isolate_dim_text_to_black'], calls)
        self.assertEqual('10.0', texts[0].name)
        self.assertTrue(task._cd_dim_text)

    def test_helper_keeps_near_white_when_it_reads_a_digit(self):
        task, calls = self._make_task([[FakeBox('1.7', x=1604)]], [])

        texts = task._cd_ocr_text(0.82, 0.86, 0.97, 0.93)

        self.assertEqual(['isolate_white_text_to_black'], calls)
        self.assertEqual('1.7', texts[0].name)
        self.assertFalse(getattr(task, '_cd_dim_text', False))

    def test_helper_in_dim_mode_reads_once(self):
        task, calls = self._make_task([[FakeBox('2.5', x=1604)]], [[FakeBox('9.0', x=1604)]])
        task._cd_dim_text = True

        texts = task._cd_ocr_text(0.82, 0.86, 0.97, 0.93)

        self.assertEqual(['isolate_dim_text_to_black'], calls)
        self.assertEqual('9.0', texts[0].name)

    def test_helper_in_dim_mode_recovers_when_empty(self):
        task, calls = self._make_task([[FakeBox('3.0', x=1604)]], [[]])
        task._cd_dim_text = True

        texts = task._cd_ocr_text(0.82, 0.86, 0.97, 0.93)

        self.assertEqual(['isolate_dim_text_to_black', 'isolate_white_text_to_black'], calls)
        self.assertEqual('3.0', texts[0].name)
        self.assertFalse(task._cd_dim_text)

    def test_helper_in_dim_mode_empty_does_not_repeat_dim_ocr(self):
        task, calls = self._make_task([[]], [[]])
        task._cd_dim_text = True

        texts = task._cd_ocr_text(0.82, 0.86, 0.97, 0.93)

        self.assertEqual(['isolate_dim_text_to_black', 'isolate_white_text_to_black'], calls)
        self.assertEqual([], texts)
        self.assertFalse(task._cd_dim_text)

    def test_refresh_cd_falls_back_on_a_dim_frame(self):
        task, _ = self._make_task([[]], [[FakeBox('10.0', x=1604)]])

        task.refresh_cd()

        self.assertEqual(10.0, task.cds[0]['resonance'])
        self.assertTrue(task._cd_dim_text)

    def test_refresh_cd_cross_boundary_dim_frame_re_ocrs_with_dim_processor(self):
        task, calls = self._make_task(
            [[]],
            [
                [FakeBox('10.0 12.0', x=1600, width=100)],
                [FakeBox('10.0', x=1604, width=30)],
                [FakeBox('12.0', x=1670, width=30)],
            ],
        )

        task.refresh_cd()

        self.assertEqual(
            [
                'isolate_white_text_to_black',
                'isolate_dim_text_to_black',
                'isolate_dim_text_to_black',
                'isolate_dim_text_to_black',
            ],
            calls,
        )
        self.assertEqual(10.0, task.cds[0]['resonance'])
        self.assertEqual(12.0, task.cds[0]['echo'])
        self.assertEqual(0, task.cds[0]['liberation'])
        self.assertTrue(task._cd_dim_text)

    def test_refresh_cd_stays_single_pass_on_a_bright_frame(self):
        task, calls = self._make_task([[FakeBox('1.7', x=1604)]], [])

        task.refresh_cd()

        self.assertEqual(['isolate_white_text_to_black'], calls)
        self.assertEqual(1.7, task.cds[0]['resonance'])
        self.assertFalse(getattr(task, '_cd_dim_text', False))


if __name__ == "__main__":
    unittest.main()
