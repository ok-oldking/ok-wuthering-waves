from types import SimpleNamespace
import unittest
from unittest.mock import Mock, call, patch

import cv2
import numpy as np

from ok import og

from config import key_config_option
from src.Labels import Labels
from src.task.DailyTask import (
    ADDITIONAL_TASKS,
    AUTO_FARM_NIGHTMARE_NEST,
    CHECK_WEEKLY_GARDEN,
    MERGE_ECHO_IF_DISCARDED_OVER_1000,
    TELEPORT_AND_FARM_4C_ECHO,
    DailyTask,
)
from src.task.FarmEchoTask import FarmEchoTask
from src.task.MergeEchoTask import FULL_BATCH_PATTERN, MANUAL_STANDARD_FUSION, MergeEchoTask
from src.task import standard_fusion as fusion
from src.task.NightmareNestTask import NightmareNestTask
from src.task.TacetTask import TacetTask
from src.task.WWOneTimeTask import WWOneTimeTask
from src.task.task_icons import task_icon


class TestMergeEchoTask(unittest.TestCase):

    def test_task_categories_and_global_bag_hotkey_metadata(self):
        executor = Mock()
        executor.scene = None
        executor.global_config.get_config.return_value = {}
        app = Mock()

        merge_task = MergeEchoTask(executor, app)
        farm_task = FarmEchoTask(executor, app)

        self.assertEqual('Echo Management', merge_task.group_name)
        self.assertEqual(task_icon('category-echo'), merge_task.group_icon)
        self.assertEqual('Daily Activities', farm_task.group_name)
        self.assertEqual(task_icon('category-daily'), farm_task.group_icon)
        self.assertNotIn("Bag Key", merge_task.default_config)
        self.assertEqual(key_config_option.default_config["Bag Key"], "b")
        self.assertIn("Bag Key", key_config_option.config_description)

    def setUp(self):
        self.task = MergeEchoTask.__new__(MergeEchoTask)
        self.task.config = {}
        self.task.tr = str
        self.task.key_config = {"Bag Key": "v"}
        self.task.ensure_main = Mock()
        self.task.send_key = Mock()
        self.task.in_team_and_world = Mock(return_value=False)
        self.task.wait_until = Mock(
            side_effect=lambda predicate, **kwargs: predicate()
        )
        self.task.click_dialog_left_button = Mock(return_value=True)
        self.task.has_discard_merge_dialog = Mock(return_value=True)
        self.task.sleep = Mock()
        self.task.wait_click_skip_dialog_confirm = Mock(return_value=True)
        self.task.wait_click_feature = Mock(return_value=True)
        self.task.click_relative = Mock()
        self.task.ocr = Mock(return_value=[])
        self.task.log_info = Mock()
        self.task.log_error = Mock()
        self.task.notify_if_not_enough = True

    def test_stops_when_selected_echoes_do_not_fill_a_batch(self):
        self.task.run()

        self.assertEqual(self.task.ensure_main.call_count, 2)
        self.task.send_key.assert_called_once_with("v")
        predicate = self.task.wait_until.call_args.args[0]
        self.assertTrue(predicate())
        self.assertEqual(
            self.task.wait_until.call_args.kwargs,
            {"time_out": 5, "raise_if_not_found": False},
        )
        self.task.ocr.assert_called_once_with(
            0.670,
            0.660,
            0.895,
            0.958,
            match=FULL_BATCH_PATTERN,
        )
        self.task.wait_click_feature.assert_called_once_with(
            Labels.echo_select_all,
            horizontal_variance=0.3,
            after_sleep=1,
        )
        self.assertEqual(
            self.task.click_relative.call_args_list,
            [
                call(0.034, 0.293, after_sleep=1),
                call(0.580, 0.911, after_sleep=4),
                call(0.602, 0.124, after_sleep=0.5, hcenter=True),
                call(0.520, 0.904, after_sleep=2, hcenter=True),
                call(0.041, 0.918, after_sleep=1),
                call(0.826, 0.840, after_sleep=0.5),
                call(0.717, 0.204, after_sleep=0.5),
                call(0.041, 0.918, after_sleep=0.5),
                call(0.310, 0.915, after_sleep=0.5),
            ],
        )

    def test_merges_full_batches_until_less_than_100_remain(self):
        self.task.wait_click_skip_dialog_confirm.side_effect = [
            True,
            False,
        ]
        self.task.ocr.side_effect = [[object()], []]

        self.task.run()

        self.assertEqual(
            self.task.wait_click_skip_dialog_confirm.call_args_list,
            [call()],
        )
        self.assertEqual(
            self.task.sleep.call_args_list,
            [call(3), call(2), call(3)],
        )
        self.assertEqual(
            self.task.wait_click_feature.call_args_list,
            [
                call(Labels.echo_select_all, horizontal_variance=0.3, after_sleep=1),
                call(Labels.echo_select_all, horizontal_variance=0.3, after_sleep=1),
            ],
        )
        self.assertEqual(
            self.task.click_relative.call_args_list[-4:],
            [
                call(0.310, 0.915, after_sleep=0.5),
                call(0.782, 0.910),
                call(0.496, 0.972, after_sleep=1, hcenter=True),
                call(0.310, 0.915, after_sleep=0.5),
            ],
        )
        self.assertEqual(self.task.ocr.call_count, 2)
        self.assertEqual(self.task.ensure_main.call_count, 2)

    def test_alerts_and_stops_when_bag_hotkey_fails(self):
        self.task.wait_until = Mock(return_value=False)

        self.task.run()

        self.task.log_error.assert_called_once_with(
            "can not open bag with hotkey v",
            notify=True,
        )
        self.task.sleep.assert_not_called()
        self.task.wait_click_skip_dialog_confirm.assert_not_called()
        self.task.click_relative.assert_not_called()
        self.assertEqual(self.task.ensure_main.call_count, 1)

    def test_alerts_and_returns_to_main_when_1000_echo_dialog_is_absent(self):
        self.task.has_discard_merge_dialog.return_value = False

        self.task.run()

        self.task.log_error.assert_called_once_with(
            "Must have 1000 discarded Echo to Run",
            notify=True,
        )
        self.assertEqual(self.task.ensure_main.call_count, 2)
        self.task.click_relative.assert_not_called()
        self.task.ocr.assert_not_called()

    def test_quietly_returns_when_not_enough_notification_is_disabled(self):
        self.task.has_discard_merge_dialog.return_value = False
        self.task.notify_if_not_enough = False

        self.task.run()

        self.task.log_error.assert_not_called()
        self.assertEqual(self.task.ensure_main.call_count, 2)
        self.task.click_relative.assert_not_called()
        self.task.ocr.assert_not_called()


class TestDailyMergeEchoTask(unittest.TestCase):

    def test_daily_claims_before_nightmare_when_tacet_rewards_were_collected(self):
        self.assert_tacet_and_nightmare_order(240, [
            call.claim_daily(), call.run_task_by_class(NightmareNestTask),
        ])

    def test_daily_claims_after_nightmare_when_tacet_yields_no_rewards(self):
        self.assert_tacet_and_nightmare_order(0, [
            call.run_task_by_class(NightmareNestTask), call.claim_daily(),
        ])

    def assert_tacet_and_nightmare_order(self, stamina_spent, expected_order):
        daily_task = DailyTask.__new__(DailyTask)
        daily_task.support_tasks = ["Tacet Suppression", "Forgery Challenge", "Simulation Challenge"]
        daily_task.config = {ADDITIONAL_TASKS: [AUTO_FARM_NIGHTMARE_NEST]}
        daily_task.open_daily = Mock(return_value=(0, False))
        daily_task.ensure_main = Mock()
        daily_task.leave_realm_after_login = Mock()
        daily_task.redeem_codes_once = Mock()
        daily_task.claim_version_rewards = Mock()
        daily_task.sleep = Mock()
        daily_task.claim_mail = Mock()
        daily_task.claim_battle_pass = Mock()
        daily_task.log_debug = Mock()
        daily_task.log_info = Mock()
        daily_task.tr = str
        actions = Mock()
        actions.farm_tacet.return_value = stamina_spent
        tacet_task = Mock()
        tacet_task.farm_tacet = actions.farm_tacet
        nightmare_task = Mock(config={"Which to Farm": ["Nightmare Purification"]})
        daily_task.get_task_by_class = Mock(
            side_effect={TacetTask: tacet_task, NightmareNestTask: nightmare_task}.__getitem__,
        )
        daily_task.run_task_by_class = actions.run_task_by_class
        daily_task.claim_daily = actions.claim_daily

        with patch.object(WWOneTimeTask, 'run'), patch.object(og, 'my_app', Mock()):
            daily_task.run()

        self.assertEqual(actions.mock_calls, [
            call.farm_tacet(daily=True, used_stamina=0, config=daily_task.config),
            *expected_order,
        ])

    def test_daily_additional_tasks_metadata(self):
        executor = Mock()
        executor.scene = None
        executor.global_config.get_config.return_value = {}

        daily_task = DailyTask(executor, Mock())

        self.assertEqual(daily_task.default_config[ADDITIONAL_TASKS], [CHECK_WEEKLY_GARDEN])
        self.assertEqual(
            daily_task.config_type[ADDITIONAL_TASKS],
            {
                "type": "multi_selection",
                "options": [
                    CHECK_WEEKLY_GARDEN,
                    AUTO_FARM_NIGHTMARE_NEST,
                    MERGE_ECHO_IF_DISCARDED_OVER_1000,
                    TELEPORT_AND_FARM_4C_ECHO,
                ],
            },
        )
        self.assertNotIn("Continue Farm After Daily", daily_task.default_config)
        self.assertNotIn(CHECK_WEEKLY_GARDEN, daily_task.default_config)
        self.assertNotIn(AUTO_FARM_NIGHTMARE_NEST, daily_task.default_config)
        self.assertNotIn(MERGE_ECHO_IF_DISCARDED_OVER_1000, daily_task.default_config)

    def test_daily_runs_only_post_daily_selected_tasks(self):
        daily_task = DailyTask.__new__(DailyTask)
        daily_task.tr = str
        daily_task.config = {
            ADDITIONAL_TASKS: [
                CHECK_WEEKLY_GARDEN,
                AUTO_FARM_NIGHTMARE_NEST,
                MERGE_ECHO_IF_DISCARDED_OVER_1000,
                TELEPORT_AND_FARM_4C_ECHO,
            ],
        }
        daily_task.check_weekly_garden = Mock()
        daily_task.check_discarded_echo = Mock()
        daily_task.log_info = Mock()

        def assert_farm_alert_was_sent(task_class):
            self.assertIs(task_class, FarmEchoTask)
            daily_task.log_info.assert_called_once_with(
                'Daily task completed, start teleport to farm 4C echo',
                notify=True,
            )

        daily_task.run_task_by_class = Mock(side_effect=assert_farm_alert_was_sent)

        daily_task.run_additional_tasks()

        daily_task.check_weekly_garden.assert_called_once_with()
        daily_task.check_discarded_echo.assert_called_once_with()
        daily_task.log_info.assert_called_once_with(
            'Daily task completed, start teleport to farm 4C echo',
            notify=True,
        )
        self.assertEqual(
            daily_task.run_task_by_class.call_args_list,
            [call(FarmEchoTask)],
        )

    def test_daily_does_not_alert_farm_echo_when_not_selected(self):
        daily_task = DailyTask.__new__(DailyTask)
        daily_task.tr = str
        daily_task.config = {ADDITIONAL_TASKS: [CHECK_WEEKLY_GARDEN]}
        daily_task.check_weekly_garden = Mock()
        daily_task.check_discarded_echo = Mock()
        daily_task.log_info = Mock()
        daily_task.run_task_by_class = Mock()

        daily_task.run_additional_tasks()

        daily_task.log_info.assert_not_called()
        daily_task.run_task_by_class.assert_not_called()

    def test_daily_suppresses_and_restores_not_enough_echo_notification(self):
        daily_task = DailyTask.__new__(DailyTask)
        daily_task.tr = str
        daily_task.info_set = Mock()
        daily_task.log_info = Mock()
        merge_echo_task = Mock()
        merge_echo_task.notify_if_not_enough = True
        daily_task.get_task_by_class = Mock(return_value=merge_echo_task)

        def assert_notification_suppressed(task_class):
            self.assertIs(task_class, MergeEchoTask)
            self.assertFalse(merge_echo_task.notify_if_not_enough)

        daily_task.run_task_by_class = Mock(side_effect=assert_notification_suppressed)

        daily_task.check_discarded_echo()

        daily_task.run_task_by_class.assert_called_once_with(MergeEchoTask)
        self.assertTrue(merge_echo_task.notify_if_not_enough)

    def test_daily_rejects_farm_echo_without_teleport(self):
        daily_task = DailyTask.__new__(DailyTask)
        daily_task.tr = str
        daily_task.config = {ADDITIONAL_TASKS: [TELEPORT_AND_FARM_4C_ECHO]}
        farm_echo_task = Mock()
        farm_echo_task.config = {"Teleport to Boss": "No"}
        daily_task.get_task_by_class = Mock(return_value=farm_echo_task)
        daily_task.log_error = Mock()
        daily_task.tr = lambda message: message

        message = 'Teleport and Farm 4C Echo requires "Teleport to Boss" to be enabled in Farm Echo Task.'
        with self.assertRaisesRegex(Exception, message):
            daily_task.validate_additional_tasks()
        daily_task.log_error.assert_not_called()

    def test_daily_rejects_nightmare_without_selection(self):
        daily_task = DailyTask.__new__(DailyTask)
        daily_task.tr = str
        daily_task.config = {ADDITIONAL_TASKS: [AUTO_FARM_NIGHTMARE_NEST]}
        nightmare_task = Mock()
        nightmare_task.config = {"Which to Farm": []}
        daily_task.get_task_by_class = Mock(return_value=nightmare_task)
        daily_task.log_error = Mock()
        daily_task.tr = lambda message: message

        message = 'Auto Farm all Nightmare Nest requires at least one "Which to Farm" option.'
        with self.assertRaisesRegex(Exception, message):
            daily_task.validate_additional_tasks()
        daily_task.log_error.assert_not_called()

    def test_daily_accepts_valid_additional_task_configs(self):
        daily_task = DailyTask.__new__(DailyTask)
        daily_task.tr = str
        daily_task.config = {
            ADDITIONAL_TASKS: [TELEPORT_AND_FARM_4C_ECHO, AUTO_FARM_NIGHTMARE_NEST],
        }
        farm_echo_task = Mock()
        farm_echo_task.config = {"Teleport to Boss": "Boss Challenge"}
        nightmare_task = Mock()
        nightmare_task.config = {"Which to Farm": ["Nightmare Purification"]}
        daily_task.get_task_by_class = Mock(
            side_effect=lambda task_class: {
                FarmEchoTask: farm_echo_task,
                NightmareNestTask: nightmare_task,
            }[task_class],
        )
        daily_task.log_error = Mock()

        self.assertTrue(daily_task.validate_additional_tasks())
        daily_task.log_error.assert_not_called()

    def test_daily_stops_before_initialization_when_additional_config_is_invalid(self):
        daily_task = DailyTask.__new__(DailyTask)
        daily_task.tr = str
        daily_task.validate_additional_tasks = Mock(side_effect=Exception('invalid additional task config'))
        daily_task.ensure_main = Mock()

        with self.assertRaisesRegex(Exception, 'invalid additional task config'):
            daily_task.run()

        daily_task.ensure_main.assert_not_called()


class TestStandardFusion(unittest.TestCase):
    def setUp(self):
        self.task = Mock()
        self.task.frame = np.full((180, 320, 3), 245, dtype=np.uint8)
        self.task.wait_until.side_effect = lambda check, **kwargs: check()

    def test_visible_discarded_requires_badge_for_each_visible_selection(self):
        names = (Labels.echo_fusion_minus.value, Labels.echo_fusion_discard.value)
        features, *_ = fusion.read_feature_crops(fusion.TEMPLATES, adjust=False, target_category_name=names)
        minus, badge = (features[name].mat for name in names)
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        self.assertFalse(fusion.visible_discarded(frame))

        def place(tile, x, y):
            h, w = tile.shape[:2]
            frame[y:y+h, x:x+w] = tile

        place(minus, 147, 72)
        place(badge, 149, 134)
        self.assertTrue(fusion.visible_discarded(frame))
        place(minus, 347, 72)
        self.assertFalse(fusion.visible_discarded(frame))
        self.assertFalse(fusion.visible_discarded(cv2.resize(frame, (1280, 720))))
        place(badge, 349, 134)
        self.assertTrue(fusion.visible_discarded(frame))
        self.assertTrue(fusion.visible_discarded(cv2.resize(frame, (1280, 720))))

    def test_missing_fusion_templates_prevent_submission(self):
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        with patch.object(fusion, 'read_feature_crops', return_value=({}, {}, None, False, set())):
            self.assertFalse(fusion.visible_discarded(frame))

    def test_manual_mode_uses_data_bank_only_when_enabled(self):
        class Chinese(MergeEchoTask):
            game_lang = 'zh_CN'

        task = Chinese.__new__(Chinese)
        task.notify_if_not_enough = True
        task.config = {MANUAL_STANDARD_FUSION: True}
        with patch.object(fusion.StandardFusion, 'run') as standard:
            task.run()
            standard.assert_called_once_with(task)

    def test_daily_keeps_bag_threshold(self):
        task = MergeEchoTask.__new__(MergeEchoTask)
        task.config = {MANUAL_STANDARD_FUSION: True}
        task.notify_if_not_enough = False
        task.ensure_main = Mock()
        task.send_key = Mock()
        task.key_config = {}
        task.wait_until = Mock(return_value=True)
        task.sleep = Mock()
        task.has_discard_merge_dialog = Mock(return_value=False)
        task.run()
        task.send_key.assert_called_once_with('b')

    def test_cross_check_batch_count(self):
        for qty, times, valid in ((4, 0, True), (5, 1, True), (35, 7, True), (99, 19, True),
                                  (100, 20, True), (35, 8, False), (101, 20, False)):
            with self.subTest(qty=qty, times=times):
                self.task.ocr.return_value = self.boxes(f'材料（{qty}/100）', f'融合次数：{times}', '标准融合')
                result = fusion.state(self.task)
                self.assertEqual(result[:2] if result else None, (qty, times) if valid else None)

    @staticmethod
    def boxes(*names):
        return [SimpleNamespace(name=name) for name in names]

    def batch(self, qty, visible=True):
        button = object()
        panel = (qty, qty // 5, button)
        self.task.ocr.return_value = self.boxes('已弃置优先', '全选')
        with patch.object(fusion, 'state', side_effect=[(0, 0, button), panel, panel]), \
                patch.object(fusion, 'visible_discarded', return_value=visible), \
                patch.object(fusion, 'finish_batch', return_value=(0, 0, button)):
            return fusion.StandardFusion.batch(self.task)

    def test_tail_batch_submits_once_and_checks_again(self):
        self.assertTrue(self.batch(35))
        self.task.click.assert_called_once()

    def test_continue_after_short_batch_and_stay_on_fusion_page(self):
        button = object()

        def panel(qty):
            return qty, qty // 5, button

        # Three reads per batch: before selection, after selection, before submit.
        # The last batch gets a fresh read instead of submitting.
        pages = [panel(n) for qty in (100, 46, 10, 2) for n in (0, qty, qty)]
        self.task.ocr.return_value = self.boxes('已弃置优先', '全选')
        with patch.object(fusion, 'navigate'), patch.object(fusion, 'state', side_effect=pages), \
                patch.object(fusion, 'visible_discarded', return_value=True), \
                patch.object(fusion, 'finish_batch', return_value=panel(0)) as finish:
            fusion.StandardFusion.run(self.task)
        self.assertEqual(4, self.task.click_relative.call_count)
        self.assertEqual(3, self.task.click.call_count)
        self.assertEqual(3, finish.call_count)
        self.task.ensure_main.assert_not_called()
        self.task.send_key.assert_not_called()

    def test_clear_remainder_and_reselect(self):
        self.task.ocr.return_value = self.boxes('已弃置优先', '全选')
        with patch.object(fusion, 'state', side_effect=[(0, 0, None), (0, 0, None), (11, 2, None)]):
            self.assertEqual((11, 2), fusion.select_materials(self.task, (1, 0, None))[:2])
        self.assertEqual(2, self.task.click_relative.call_count)

    def test_empty_after_retry_does_not_loop(self):
        self.task.ocr.return_value = self.boxes('已弃置优先', '全选')
        with patch.object(fusion, 'state', return_value=(0, 0, None)):
            self.assertFalse(fusion.StandardFusion.batch(self.task))
        self.assertEqual(2, self.task.click_relative.call_count)
        self.task.click.assert_not_called()

    def test_delayed_material_count(self):
        self.task.ocr.return_value = self.boxes('已弃置优先', '全选')
        with patch.object(fusion, 'state', side_effect=[(2, 0, None), (8, 1, None)]):
            self.assertEqual((8, 1), fusion.select_materials(self.task, (0, 0, None))[:2])
        self.task.click_relative.assert_called_once()

    def test_full_batch_requests_next_page(self):
        self.assertTrue(self.batch(100))
        self.task.click.assert_called_once()

    def test_below_five_never_submits(self):
        self.assertFalse(self.batch(4))
        self.task.click.assert_not_called()

    def test_unverified_discard_marks_stop_submission(self):
        with self.assertRaises(RuntimeError):
            self.batch(35, visible=False)
        self.task.click.assert_not_called()

    def test_missing_confirmation_never_clicks(self):
        self.task.ocr.return_value = self.boxes('是否消耗材料')
        with self.assertRaises(RuntimeError):
            fusion.finish_batch(self.task)
        self.task.click.assert_not_called()
        self.task.click_relative.assert_not_called()

    def test_disappearing_button_stops_without_clicking(self):
        with patch.object(fusion, 'after_submit', side_effect=[object(), None, None]):
            with self.assertRaises(RuntimeError):
                fusion.finish_batch(self.task)
        self.task.click.assert_not_called()

    def test_confirmation_requires_light_panel_and_unique_button(self):
        self.task.ocr.return_value = self.boxes('确认', '确认')
        self.assertIsNone(fusion.after_submit(self.task))
        self.task.frame.fill(0)
        self.task.ocr.return_value = self.boxes('确认')
        self.assertIsNone(fusion.after_submit(self.task))

    def test_repeated_confirmation_is_bounded(self):
        self.task.ocr.side_effect = lambda *area: self.boxes(
            '消耗材料中包含稀有度较高的声骸，请确认是否继续？' if area == fusion.WARNING_AREA else '确认')
        with self.assertRaisesRegex(RuntimeError, '反复出现'):
            fusion.finish_batch(self.task)
        self.assertEqual(4, self.task.click.call_count)
        self.task.click_relative.assert_not_called()

    def test_unknown_or_changed_warning_stops_before_confirmation(self):
        known = '消耗材料中包含品质较高的声骸，请确认是否继续？'
        for texts in ([''], ['消耗材料中包含品质较高的声骸，请确认是否继续购买？'], [known, '是否消耗星声？']):
            with self.subTest(texts=texts):
                warnings = iter(texts)
                self.task.ocr.side_effect = lambda *area: self.boxes(
                    next(warnings) if area == fusion.WARNING_AREA else '确认')
                with self.assertRaisesRegex(RuntimeError, '未能核对'):
                    fusion.finish_batch(self.task)
                self.task.click.assert_not_called()
                self.task.screenshot.assert_called_once()
                self.task.screenshot.reset_mock()

    def test_consecutive_known_prompts_and_result_then_escape(self):
        right = self.boxes('确认')

        def read(*area):
            if area == fusion.RESULT_AREA:
                return self.boxes('获得声骸') if self.task.click.call_count == 2 else []
            if area == fusion.WARNING_AREA:
                kind = '品质较高和稀有度较高' if self.task.click.called else '品质较高'
                return self.boxes(f'消耗材料中包含{kind}的声骸,', '请确认 是否继续?')
            self.assertEqual(fusion.CONFIRM_AREA, area)
            return right

        self.task.ocr.side_effect = read
        with patch.object(fusion, 'state', side_effect=[None, (0, 0, object())]):
            self.assertEqual(fusion.finish_batch(self.task)[:2], (0, 0))
        self.assertEqual([call(right[0], after_sleep=.8)] * 2, self.task.click.call_args_list)
        self.task.send_key.assert_called_once_with('esc', after_sleep=1)

    def test_result_without_dialog(self):
        self.task.ocr.return_value = self.boxes('获得声骸')
        with patch.object(fusion, 'state', return_value=(0, 0, object())):
            fusion.finish_batch(self.task)
        self.task.click.assert_not_called()
        self.task.click_relative.assert_called_once()
        self.task.send_key.assert_not_called()


if __name__ == "__main__":
    unittest.main()
