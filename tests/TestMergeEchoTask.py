from pathlib import Path
import unittest
from unittest.mock import Mock, call, patch

import cv2
from ok import og
from ok.feature.FeatureSet import FeatureSet

from config import key_config_option
from src.Labels import Labels
from src.task.DailyTask import (
    ADDITIONAL_TASKS,
    AUTO_FARM_NIGHTMARE_NEST,
    CHECK_WEEKLY_GARDEN,
    LEGACY_MERGE_ECHO_OPTION,
    MERGE_UNLOCKED_ECHOES,
    TELEPORT_AND_FARM_4C_ECHO,
    DailyTask,
)
from src.task.FarmEchoTask import FarmEchoTask
from src.task.MergeEchoTask import (
    DATA_BANK_MERGE_TAB_FEATURE,
    ESC_DATA_BANK_FEATURE,
    FULL_BATCH_PATTERN,
    MergeEchoTask,
)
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
        self.assertEqual('♻️ Merge Unlocked Echoes', merge_task.name)
        self.assertEqual(
            'Merge all unlocked Echoes in full batches of 100 via Data Bank Standard Merge. '
            'Lock Echoes you want to keep first!',
            merge_task.description,
        )
        self.assertEqual('Daily Activities', farm_task.group_name)
        self.assertEqual(task_icon('category-daily'), farm_task.group_icon)
        self.assertNotIn("Bag Key", merge_task.default_config)
        self.assertEqual(key_config_option.default_config["Bag Key"], "b")
        self.assertIn("Bag Key", key_config_option.config_description)

    def setUp(self):
        self.task = MergeEchoTask.__new__(MergeEchoTask)
        self.task.tr = str
        self.task.ensure_main = Mock()
        self.task.send_key = Mock()
        self.task.open_esc_menu = Mock()
        self.task.find_one = Mock(return_value=None)
        self.task.wait_feature = Mock(return_value=True)
        self.task.wait_click_feature = Mock(return_value=True)
        self.task.box_of_screen = Mock(side_effect=lambda *args: args)
        self.task.sleep = Mock()
        self.task.wait_click_skip_dialog_confirm = Mock(return_value=False)
        self.task.click_relative = Mock()
        self.task.ocr = Mock(return_value=[])
        self.task.log_info = Mock()
        self.task.log_error = Mock()
        self.task.notify_if_not_enough = True

    def test_stops_when_selected_echoes_do_not_fill_a_batch(self):
        self.task.run()

        self.assertEqual(self.task.ensure_main.call_count, 2)
        self.task.send_key.assert_called_once_with('esc', after_sleep=1)
        self.task.wait_feature.assert_called_once_with(
            Labels.esc_setting,
            time_out=5,
            raise_if_not_found=False,
        )
        self.task.ocr.assert_called_once_with(
            0.670,
            0.660,
            0.895,
            0.958,
            match=FULL_BATCH_PATTERN,
        )
        self.assertEqual(
            self.task.wait_click_feature.call_args_list,
            [
                call(
                    ESC_DATA_BANK_FEATURE,
                    box=(0.40, 0.10, 0.95, 0.85),
                    time_out=5,
                    raise_if_not_found=False,
                    after_sleep=1.5,
                ),
                call(
                    DATA_BANK_MERGE_TAB_FEATURE,
                    box=(0.0, 0.35, 0.12, 0.75),
                    time_out=5,
                    raise_if_not_found=False,
                    after_sleep=1.5,
                ),
                call(
                    Labels.echo_select_all,
                    horizontal_variance=0.3,
                    after_sleep=1,
                ),
            ],
        )
        self.assertEqual(
            self.task.click_relative.call_args_list,
            [
                call(0.602, 0.124, after_sleep=0.5, hcenter=True),
                call(0.520, 0.904, after_sleep=2, hcenter=True),
                call(0.310, 0.915, after_sleep=0.5),
            ],
        )

    def test_merges_full_batches_handling_confirm_dialog_and_no_dialog(self):
        self.task.wait_click_skip_dialog_confirm.side_effect = [True, False]
        self.task.wait_click_feature.side_effect = [
            True,   # esc_data_bank
            True,   # data_bank_merge_tab
            True,   # echo_select_all (batch 1)
            True,   # echo_select_all (batch 2)
            False,  # confirm fallback not present (batch 2)
            True,   # echo_select_all (batch 3, < 100)
        ]
        self.task.ocr.side_effect = [[object()], [object()], []]

        self.task.run()

        self.assertEqual(
            self.task.wait_click_skip_dialog_confirm.call_args_list,
            [call(time_out=1.5), call(time_out=1.5)],
        )
        self.assertEqual(
            self.task.sleep.call_args_list,
            [call(0.5), call(3), call(3)],
        )
        self.assertEqual(
            self.task.click_relative.call_args_list,
            [
                call(0.602, 0.124, after_sleep=0.5, hcenter=True),
                call(0.520, 0.904, after_sleep=2, hcenter=True),
                # Batch 1: confirm dialog shown -> click merge again
                call(0.310, 0.915, after_sleep=0.5),
                call(0.782, 0.910),
                call(0.782, 0.910),
                call(0.496, 0.972, after_sleep=1, hcenter=True),
                # Batch 2: no dialog -> single merge click
                call(0.310, 0.915, after_sleep=0.5),
                call(0.782, 0.910),
                call(0.496, 0.972, after_sleep=1, hcenter=True),
                # Batch 3: < 100 -> stop
                call(0.310, 0.915, after_sleep=0.5),
            ],
        )
        self.assertEqual(self.task.ocr.call_count, 3)
        self.assertEqual(self.task.ensure_main.call_count, 2)

    def test_alerts_and_stops_when_esc_menu_fails(self):
        self.task.wait_feature = Mock(return_value=False)

        self.task.run()

        self.task.open_esc_menu.assert_called_once_with()
        self.task.log_error.assert_called_once_with(
            "Failed to open ESC menu",
            notify=True,
        )
        self.task.wait_click_feature.assert_not_called()
        self.task.click_relative.assert_not_called()
        self.assertEqual(self.task.ensure_main.call_count, 2)

    def test_alerts_and_stops_when_data_bank_icon_missing(self):
        self.task.wait_click_feature = Mock(return_value=False)

        self.task.run()

        self.task.log_error.assert_called_once_with(
            "Failed to open Data Bank",
            notify=True,
        )
        self.task.click_relative.assert_not_called()
        self.task.ocr.assert_not_called()
        self.assertEqual(self.task.ensure_main.call_count, 2)

    def test_alerts_and_stops_when_data_merge_tab_missing(self):
        self.task.wait_click_feature = Mock(side_effect=[True, False])

        self.task.run()

        self.task.log_error.assert_called_once_with(
            "Failed to open Data Merge tab",
            notify=True,
        )
        self.task.click_relative.assert_not_called()
        self.task.ocr.assert_not_called()
        self.assertEqual(self.task.ensure_main.call_count, 2)

    def test_data_bank_icon_templates_match_positive_and_reject_negative(self):
        template_folder = str(Path('assets/templates').resolve())
        features = FeatureSet(
            False,
            None,
            0.002,
            0.002,
            default_threshold=0.85,
            template_folder=template_folder,
        )
        esc_img = cv2.imread('ok_templates/esc_menu_data_bank.png')
        db_img = cv2.imread('ok_templates/data_bank_overview.png')
        self.assertIsNotNone(esc_img)
        self.assertIsNotNone(db_img)

        pos_esc = features.find_feature(esc_img, ESC_DATA_BANK_FEATURE, threshold=0.85)
        pos_db = features.find_feature(db_img, DATA_BANK_MERGE_TAB_FEATURE, threshold=0.85)
        self.assertEqual(len(pos_esc), 1)
        self.assertLessEqual(abs(pos_esc[0].x - 1168), 1)
        self.assertLessEqual(abs(pos_esc[0].y - 363), 1)
        self.assertEqual(len(pos_db), 1)
        self.assertLessEqual(abs(pos_db[0].x - 35), 1)
        self.assertLessEqual(abs(pos_db[0].y - 470), 1)

        self.assertEqual(features.find_feature(db_img, ESC_DATA_BANK_FEATURE, threshold=0.85), [])
        self.assertEqual(features.find_feature(esc_img, DATA_BANK_MERGE_TAB_FEATURE, threshold=0.85), [])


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
                    MERGE_UNLOCKED_ECHOES,
                    TELEPORT_AND_FARM_4C_ECHO,
                ],
            },
        )
        self.assertNotIn("Continue Farm After Daily", daily_task.default_config)
        self.assertNotIn(CHECK_WEEKLY_GARDEN, daily_task.default_config)
        self.assertNotIn(AUTO_FARM_NIGHTMARE_NEST, daily_task.default_config)
        self.assertNotIn(MERGE_UNLOCKED_ECHOES, daily_task.default_config)

    def test_daily_migrates_legacy_merge_echo_option_in_post_init(self):
        executor = Mock()
        executor.scene = None
        executor.global_config.get_config.return_value = {}

        daily_task = DailyTask(executor, Mock())
        daily_task.config = {
            ADDITIONAL_TASKS: [CHECK_WEEKLY_GARDEN, LEGACY_MERGE_ECHO_OPTION],
        }
        daily_task.post_init()

        self.assertEqual(
            daily_task.config[ADDITIONAL_TASKS],
            [CHECK_WEEKLY_GARDEN, MERGE_UNLOCKED_ECHOES],
        )

    def test_daily_runs_only_post_daily_selected_tasks(self):
        daily_task = DailyTask.__new__(DailyTask)
        daily_task.tr = str
        daily_task.config = {
            ADDITIONAL_TASKS: [
                CHECK_WEEKLY_GARDEN,
                AUTO_FARM_NIGHTMARE_NEST,
                MERGE_UNLOCKED_ECHOES,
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


if __name__ == "__main__":
    unittest.main()
