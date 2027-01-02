import unittest
from datetime import datetime
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ok import TaskDisabledException
from src.task.BaseCombatTask import CharRevivedException
from src.task import WeeklyBossDay
from src.task.DailyTask import DailyTask, CLAIM_VERSION_REWARDS, USE_ECHO_BOX_FOR_DAILY
from src.task.account.RuntimeTaskConfig import RuntimeTaskConfig, account_task_config


WEEKLY_BOSS = WeeklyBossDay.weekly_boss_names()[0]


class TestWeeklyBossDayHelpers(unittest.TestCase):
    def test_is_override_day_requires_enabled_and_selected_weekday(self):
        monday = datetime(2026, 12, 28, 10, 0)
        self.assertFalse(WeeklyBossDay.is_override_day({}, monday))
        self.assertFalse(WeeklyBossDay.is_override_day({
            WeeklyBossDay.WEEKLY_OVERRIDE_ENABLED: False,
            WeeklyBossDay.WEEKLY_OVERRIDE_DAYS: ['Monday'],
        }, monday))
        self.assertFalse(WeeklyBossDay.is_override_day({
            WeeklyBossDay.WEEKLY_OVERRIDE_ENABLED: True,
            WeeklyBossDay.WEEKLY_OVERRIDE_DAYS: ['Tuesday'],
        }, monday))
        self.assertTrue(WeeklyBossDay.is_override_day({
            WeeklyBossDay.WEEKLY_OVERRIDE_ENABLED: True,
            WeeklyBossDay.WEEKLY_OVERRIDE_DAYS: ['Monday', 'Friday'],
        }, monday))

    def test_weekday_rolls_over_at_0400_game_reset_for_multi_account_runs(self):
        monday_midnight = datetime(2026, 12, 28, 0, 30)
        self.assertEqual(6, WeeklyBossDay.current_weekday_index(monday_midnight))
        self.assertEqual(6, WeeklyBossDay.current_weekday_index(datetime(2026, 12, 28, 3, 59)))
        self.assertEqual(0, WeeklyBossDay.current_weekday_index(datetime(2026, 12, 28, 4, 0)))
        sunday_config = {
            WeeklyBossDay.WEEKLY_OVERRIDE_ENABLED: True,
            WeeklyBossDay.WEEKLY_OVERRIDE_DAYS: ['Sunday'],
        }
        monday_config = {
            WeeklyBossDay.WEEKLY_OVERRIDE_ENABLED: True,
            WeeklyBossDay.WEEKLY_OVERRIDE_DAYS: ['Monday'],
        }
        self.assertTrue(WeeklyBossDay.is_override_day(sunday_config, monday_midnight))
        self.assertFalse(WeeklyBossDay.is_override_day(monday_config, monday_midnight))
        self.assertFalse(WeeklyBossDay.is_override_day(sunday_config, datetime(2026, 12, 28, 4, 0)))
        self.assertTrue(WeeklyBossDay.is_override_day(monday_config, datetime(2026, 12, 28, 4, 0)))

    def test_weekday_aliases_support_english_chinese_and_numbers(self):
        for value in ('Monday', '周一', '星期一', '礼拜一', '1', 1):
            self.assertEqual(WeeklyBossDay.selected_weekday_indexes([value]), {0})
        self.assertEqual(
            WeeklyBossDay.selected_weekday_indexes(['Saturday', '周日', '7']),
            {5, 6},
        )
        self.assertEqual(WeeklyBossDay.selected_weekday_indexes(None), set())

    def test_resolve_boss_accepts_name_number_and_rejects_invalid(self):
        names = WeeklyBossDay.weekly_boss_names()
        self.assertEqual(WeeklyBossDay.resolve_weekly_boss_index(names[0]), 1)
        self.assertEqual(WeeklyBossDay.resolve_weekly_boss_index(names[-1]), len(names))
        self.assertEqual(WeeklyBossDay.resolve_weekly_boss_index('2'), 2)
        self.assertEqual(WeeklyBossDay.resolve_weekly_boss_index(3), 3)
        for value in ('', '不存在', 0, len(names) + 1):
            with self.subTest(value=value):
                with self.assertRaises(ValueError):
                    WeeklyBossDay.resolve_weekly_boss_index(value)

    def test_parse_runs_and_level_are_safe(self):
        self.assertEqual(WeeklyBossDay.parse_runs(None), 3)
        self.assertEqual(WeeklyBossDay.parse_runs('bad'), 3)
        self.assertEqual(WeeklyBossDay.parse_runs('0'), 1)
        self.assertEqual(WeeklyBossDay.parse_runs('99'), 9)
        self.assertEqual(WeeklyBossDay.parse_level('90'), '90')
        self.assertEqual(WeeklyBossDay.parse_level('bad'), '80')

    def test_weekly_challenge_config_restores_actor_state(self):
        initial = {'Teleport to Boss': 'No', 'Which Weekly Boss to Teleport': 4}
        actor = SimpleNamespace(
            config=initial,
            default_config={'Teleport to Boss': 'No', 'Which Weekly Boss to Teleport': 4,
                            'Boss Level': '80', 'Boss': 'Other'},
            _portrait_target=('Weekly Challenge', 999, 'saved', object()),
        )
        with WeeklyBossDay.weekly_challenge_config(actor, 2, '90', 3, 7) as config:
            self.assertIsInstance(config, RuntimeTaskConfig)
            self.assertEqual(config['Teleport to Boss'], 'Weekly Challenge')
            self.assertEqual(config['Which Weekly Boss to Teleport'], 2)
            self.assertEqual(config['Which Weekly Boss to Teleport'], 2)
            self.assertEqual(config['Boss Level'], '90')
            self.assertEqual(config['Repeat Farm Count'], 3)
            self.assertEqual(config['Max Recovery Retries'], 7)
            self.assertEqual(config['_weekly_portrait'], 0)
            self.assertIsNone(actor._portrait_target)
        self.assertIs(actor.config, initial)
        self.assertEqual(initial, {'Teleport to Boss': 'No', 'Which Weekly Boss to Teleport': 4})
        self.assertEqual(actor._portrait_target[:3], ('Weekly Challenge', 999, 'saved'))


class TestWeeklyBossDayFlow(unittest.TestCase):
    def make_actor(self):
        actor = SimpleNamespace(
            default_config={'Teleport to Boss': 'No'},
            config={'Teleport to Boss': 'No'},
            _portrait_target=None,
            combat_end_condition=None,
            combat_wait_time=0,
            calls=[],
            logs=[],
        )

        def record(name):
            return lambda *args, **kwargs: actor.calls.append((name, args, kwargs))

        actor.log_info = record('info')
        actor.log_warning = record('warning')
        actor.log_debug = record('debug')
        actor.in_realm = lambda: False
        actor.manage_boss_parameters = record('manage')
        actor.init_parameters = record('init')
        actor.in_realm_check = record('in_realm_check')
        actor.teleport_to_configured_boss_and_prepare = record('teleport')
        actor.ensure_main = record('ensure_main')
        actor.sleep = lambda seconds: None
        actor.check_health_bar = lambda: True
        return actor

    def test_result_buttons_accepts_localized_labels(self):
        actor = SimpleNamespace()
        exit_box = SimpleNamespace(name='退出副本')
        retry_box = SimpleNamespace(name='重新挑战')
        actor.ocr = Mock(return_value=[exit_box, retry_box])
        buttons = WeeklyBossDay._result_buttons(actor)
        self.assertEqual(buttons, {'exit': exit_box, 'retry': retry_box})

        actor.ocr = Mock(return_value=[SimpleNamespace(name='Exit'), SimpleNamespace(name='Rechallenge')])
        buttons = WeeklyBossDay._result_buttons(actor)
        self.assertIsNotNone(buttons)

    def test_claim_dialog_is_not_confused_with_result_screen(self):
        actor = SimpleNamespace(find_one=Mock(return_value=True), ocr=Mock(return_value=[]))
        with patch.object(WeeklyBossDay, '_result_buttons',
                          return_value={'exit': object(), 'retry': object()}):
            self.assertFalse(WeeklyBossDay._claim_dialog_open(actor))

        actor.find_one = Mock(return_value=None)
        actor.ocr = Mock(return_value=[SimpleNamespace(name='领取奖励需消耗 60 点结晶波片')])
        with patch.object(WeeklyBossDay, '_result_buttons', return_value=None):
            self.assertTrue(WeeklyBossDay._claim_dialog_open(actor))

    def test_claim_reward_confirms_single_claim_and_waits_for_result(self):
        actor = SimpleNamespace(
            sleep=Mock(),
            click_dialog_left_button=Mock(),
            click_dialog_right_button=Mock(),
            wait_until=Mock(return_value=True),
        )
        with patch.object(WeeklyBossDay, '_claim_dialog_open', return_value=True), \
                patch.object(WeeklyBossDay, '_claim_cost', return_value=60):
            self.assertTrue(WeeklyBossDay._claim_weekly_reward(actor))
        actor.click_dialog_right_button.assert_called_once()
        actor.click_dialog_left_button.assert_not_called()

    def test_claim_reward_without_cost_uses_left_single_claim(self):
        actor = SimpleNamespace(
            sleep=Mock(),
            click_dialog_left_button=Mock(),
            click_dialog_right_button=Mock(),
            wait_until=Mock(return_value=True),
        )
        with patch.object(WeeklyBossDay, '_claim_dialog_open', return_value=True), \
                patch.object(WeeklyBossDay, '_claim_cost', return_value=None):
            self.assertTrue(WeeklyBossDay._claim_weekly_reward(actor))
        actor.click_dialog_left_button.assert_called_once()
        actor.click_dialog_right_button.assert_not_called()

    def test_claim_reward_rejects_unexpected_cost(self):
        actor = SimpleNamespace(
            sleep=Mock(),
            click_dialog_left_button=Mock(),
            click_dialog_right_button=Mock(),
            wait_until=Mock(return_value=True),
        )
        with patch.object(WeeklyBossDay, '_claim_dialog_open', return_value=True), \
                patch.object(WeeklyBossDay, '_claim_cost', return_value=30):
            with self.assertRaises(RuntimeError):
                WeeklyBossDay._claim_weekly_reward(actor)
        actor.click_dialog_left_button.assert_not_called()
        actor.click_dialog_right_button.assert_not_called()

    def test_claim_reward_returns_false_when_already_on_result_screen(self):
        actor = SimpleNamespace(sleep=Mock(), click_dialog_left_button=Mock(),
                                click_dialog_right_button=Mock())
        result = {'exit': object(), 'retry': object()}
        with patch.object(WeeklyBossDay, '_claim_dialog_open', return_value=False), \
                patch.object(WeeklyBossDay, '_result_buttons', return_value=result):
            self.assertFalse(WeeklyBossDay._claim_weekly_reward(actor))
        actor.click_dialog_left_button.assert_not_called()

    def test_three_runs_claim_restart_then_leave_and_restore_end_condition(self):
        actor = self.make_actor()
        original_condition = object()
        actor.combat_end_condition = original_condition
        actor.combat_once = Mock()
        claim = Mock(return_value=True)
        restart = Mock()
        leave = Mock()
        with patch.object(WeeklyBossDay, '_prepare_actor') as prepare, \
                patch.object(WeeklyBossDay, '_claim_weekly_reward', claim), \
                patch.object(WeeklyBossDay, '_restart_weekly_challenge', restart), \
                patch.object(WeeklyBossDay, '_leave_weekly_challenge', leave):
            completed = WeeklyBossDay._run_weekly_boss_claims(actor, runs=3,
                                                               max_recovery_retries=10)
        self.assertEqual(completed.completed, 3)
        self.assertEqual(completed.claimed, 3)
        self.assertEqual(completed.runs, 3)
        self.assertTrue(completed.complete)
        prepare.assert_called_once_with(actor)
        self.assertEqual(actor.combat_once.call_count, 3)
        self.assertEqual(claim.call_count, 3)
        self.assertEqual(restart.call_count, 2)
        leave.assert_called_once_with(actor)
        self.assertIs(actor.combat_end_condition, original_condition)

    def test_claimed_count_is_tracked_separately_from_completed_runs(self):
        actor = self.make_actor()
        actor.combat_once = Mock()
        with patch.object(WeeklyBossDay, '_prepare_actor'), \
                patch.object(WeeklyBossDay, '_claim_weekly_reward', side_effect=[True, False, True]), \
                patch.object(WeeklyBossDay, '_restart_weekly_challenge'), \
                patch.object(WeeklyBossDay, '_leave_weekly_challenge'):
            result = WeeklyBossDay._run_weekly_boss_claims(actor, runs=3, max_recovery_retries=10)
        self.assertEqual(result.completed, 3)
        self.assertEqual(result.claimed, 2)
        self.assertEqual(result.runs, 3)
        self.assertFalse(result.complete)

    def test_weekly_end_condition_tracks_health_bar(self):
        actor = self.make_actor()
        actor.check_health_bar = Mock(side_effect=[True, False])
        seen = []

        def combat_once(**kwargs):
            seen.append(actor.combat_end_condition())

        actor.combat_once = combat_once
        with patch.object(WeeklyBossDay, '_prepare_actor'), \
                patch.object(WeeklyBossDay, '_claim_weekly_reward', return_value=True), \
                patch.object(WeeklyBossDay, '_restart_weekly_challenge'), \
                patch.object(WeeklyBossDay, '_leave_weekly_challenge'):
            WeeklyBossDay._run_weekly_boss_claims(actor, runs=2, max_recovery_retries=10)
        self.assertEqual(seen, [False, True])

    def test_revived_character_retries_teleport(self):
        actor = self.make_actor()
        actor.combat_once = Mock(side_effect=[CharRevivedException('dead'), None])
        with patch.object(WeeklyBossDay, '_prepare_actor'), \
                patch.object(WeeklyBossDay, '_claim_weekly_reward', return_value=True), \
                patch.object(WeeklyBossDay, '_leave_weekly_challenge'):
            completed = WeeklyBossDay._run_weekly_boss_claims(actor, runs=1,
                                                               max_recovery_retries=3)
        self.assertEqual(completed.completed, 1)
        self.assertEqual(completed.claimed, 1)
        self.assertEqual(
            sum(1 for call in actor.calls if call[0] == 'teleport'), 2)
        self.assertIn(('ensure_main', (), {'time_out': 120}), actor.calls)

    def test_recovery_limit_returns_completed_count(self):
        actor = self.make_actor()
        actor.combat_once = Mock(side_effect=CharRevivedException('dead'))
        with patch.object(WeeklyBossDay, '_prepare_actor'), \
                patch.object(WeeklyBossDay, '_claim_weekly_reward') as claim:
            completed = WeeklyBossDay._run_weekly_boss_claims(actor, runs=3,
                                                               max_recovery_retries=1)
        self.assertEqual(completed.completed, 0)
        self.assertEqual(completed.claimed, 0)
        self.assertFalse(completed.complete)
        claim.assert_not_called()
        self.assertEqual(
            sum(1 for call in actor.calls if call[0] == 'teleport'), 1)

    def test_disabled_task_exception_is_not_swallowed(self):
        actor = self.make_actor()
        actor.combat_once = Mock(side_effect=TaskDisabledException())
        with patch.object(WeeklyBossDay, '_prepare_actor'), \
                patch.object(WeeklyBossDay, '_claim_weekly_reward'):
            with self.assertRaises(TaskDisabledException):
                WeeklyBossDay._run_weekly_boss_claims(actor, runs=3, max_recovery_retries=3)


class TestDailyTaskWeeklyOverride(unittest.TestCase):
    def make_task(self, config=None):
        task = object.__new__(DailyTask)
        task.tr = str
        task.config = {
            CLAIM_VERSION_REWARDS: False,
            USE_ECHO_BOX_FOR_DAILY: True,
            WeeklyBossDay.WEEKLY_OVERRIDE_ENABLED: True,
            WeeklyBossDay.WEEKLY_OVERRIDE_BOSS: WEEKLY_BOSS,
            WeeklyBossDay.WEEKLY_OVERRIDE_RUNS: 3,
            WeeklyBossDay.WEEKLY_OVERRIDE_LEVEL: '80',
        }
        if config:
            task.config.update(config)
        task.validate_additional_tasks = Mock()
        task.info_set = Mock()
        task.ensure_main = Mock()
        task.leave_realm_after_login = Mock()
        task.redeem_codes_once = Mock()
        task.claim_version_rewards = Mock()
        task.run_regular_daily = Mock()
        task.run_weekly_boss_day_override = Mock(
            return_value=WeeklyBossDay.WeeklyBossDayResult(3, 3, 3))
        task.claim_mail = Mock()
        task.sleep = Mock()
        task.claim_battle_pass = Mock(return_value=True)
        task.run_additional_tasks = Mock()
        task.complete_daily_with_echo_box = Mock()
        task.log_info = Mock()
        task.log_warning = Mock()
        return task

    def test_override_day_runs_weekly_boss_instead_of_regular_daily(self):
        task = self.make_task()
        with patch('src.task.DailyTask.WWOneTimeTask.run'), \
                patch('src.task.BaseWWTask.og') as mocked_og, \
                patch('src.task.DailyTask.is_override_day', return_value=True):
            mocked_og.my_app = SimpleNamespace(logged_in=False)
            task.run()
        task.run_weekly_boss_day_override.assert_called_once()
        task.run_regular_daily.assert_not_called()
        task.complete_daily_with_echo_box.assert_not_called()
        task.run_additional_tasks.assert_called_once()
        task.claim_mail.assert_called_once()

    def test_normal_day_runs_regular_daily_and_keeps_echo_box(self):
        task = self.make_task()
        with patch('src.task.DailyTask.WWOneTimeTask.run'), \
                patch('src.task.BaseWWTask.og') as mocked_og, \
                patch('src.task.DailyTask.is_override_day', return_value=False):
            mocked_og.my_app = SimpleNamespace(logged_in=False)
            task.run()
        task.run_regular_daily.assert_called_once()
        task.run_weekly_boss_day_override.assert_not_called()
        task.complete_daily_with_echo_box.assert_called_once()

    def test_override_helper_passes_per_account_settings_and_claims_daily(self):
        task = self.make_task()
        task.config[WeeklyBossDay.WEEKLY_OVERRIDE_BOSS] = WeeklyBossDay.weekly_boss_names()[2]
        task.config[WeeklyBossDay.WEEKLY_OVERRIDE_RUNS] = '4'
        task.config[WeeklyBossDay.WEEKLY_OVERRIDE_LEVEL] = '90'
        task.info_set = Mock()
        task.log_info = Mock()
        task.log_warning = Mock()
        task.claim_daily = Mock()
        farm_task = Mock()
        task.get_task_by_class = Mock(return_value=farm_task)
        with patch('src.task.DailyTask.run_weekly_boss_day',
                   return_value=WeeklyBossDay.WeeklyBossDayResult(4, 4, 4)) as run:
            result = DailyTask.run_weekly_boss_day_override(task)
        self.assertEqual(result.completed, 4)
        self.assertTrue(result.complete)
        run.assert_called_once_with(farm_task, 3, runs=4, level='90')
        task.ensure_main.assert_called_once_with(time_out=120)
        task.claim_daily.assert_called_once()
        self.assertIn('跳过常规体力刷取', task.log_info.call_args.args[0])
        task.log_warning.assert_not_called()

    def test_override_helper_partial_rewards_keeps_regular_daily(self):
        task = self.make_task()
        task.log_info = Mock()
        task.log_warning = Mock()
        task.claim_daily = Mock()
        task.get_task_by_class = Mock(return_value=Mock())
        partial = WeeklyBossDay.WeeklyBossDayResult(completed=2, claimed=2, runs=3)
        with patch('src.task.DailyTask.run_weekly_boss_day', return_value=partial):
            result = DailyTask.run_weekly_boss_day_override(task)
        self.assertIs(partial, result)
        self.assertFalse(result.complete)
        task.ensure_main.assert_called_once_with(time_out=120)
        task.claim_daily.assert_not_called()
        message = task.log_warning.call_args.args[0]
        self.assertIn('未全部领奖', message)
        self.assertIn('不跳过常规体力刷取', message)
        self.assertIn('完成 2/3 次', message)

    def test_override_helper_exhausted_weekly_rewards_keeps_regular_daily(self):
        task = self.make_task()
        task.log_info = Mock()
        task.log_warning = Mock()
        task.claim_daily = Mock()
        task.get_task_by_class = Mock(return_value=Mock())
        exhausted = WeeklyBossDay.WeeklyBossDayResult(completed=3, claimed=0, runs=3)
        with patch('src.task.DailyTask.run_weekly_boss_day', return_value=exhausted):
            result = DailyTask.run_weekly_boss_day_override(task)
        self.assertFalse(result.complete)
        task.claim_daily.assert_not_called()
        self.assertIn('已领取 0 次', task.log_warning.call_args.args[0])

    def test_override_helper_falls_back_to_regular_daily_on_partial_run(self):
        task = self.make_task()
        task.run_weekly_boss_day_override.return_value = WeeklyBossDay.WeeklyBossDayResult(1, 1, 3)
        with patch('src.task.DailyTask.WWOneTimeTask.run'), \
                patch('src.task.BaseWWTask.og') as mocked_og, \
                patch('src.task.DailyTask.is_override_day', return_value=True):
            mocked_og.my_app = SimpleNamespace(logged_in=False)
            task.run()
        task.run_weekly_boss_day_override.assert_called_once()
        task.run_regular_daily.assert_called_once()
        task.complete_daily_with_echo_box.assert_called_once()

    def test_daily_config_includes_weekly_override_controls(self):
        executor = SimpleNamespace(scene=None, text_fix={},
                                   global_config=SimpleNamespace(get_config=lambda name: {}))
        task = DailyTask(executor, None)
        for key in (WeeklyBossDay.WEEKLY_OVERRIDE_ENABLED, WeeklyBossDay.WEEKLY_OVERRIDE_DAYS,
                    WeeklyBossDay.WEEKLY_OVERRIDE_BOSS, WeeklyBossDay.WEEKLY_OVERRIDE_RUNS,
                    WeeklyBossDay.WEEKLY_OVERRIDE_LEVEL):
            self.assertIn(key, task.default_config)
            self.assertIn(key, task.config_description)
            self.assertIn(key, task.config_type)
        enabled_help = task.config_description[WeeklyBossDay.WEEKLY_OVERRIDE_ENABLED]
        days_help = task.config_description[WeeklyBossDay.WEEKLY_OVERRIDE_DAYS]
        for help_text in (enabled_help, days_help):
            self.assertIn('local time', help_text)
            self.assertIn('04:00', help_text)
        self.assertIn('time zone', enabled_help)
        self.assertEqual(task.config_type[WeeklyBossDay.WEEKLY_OVERRIDE_DAYS]['type'], 'multi_selection')
        self.assertEqual(task.config_type[WeeklyBossDay.WEEKLY_OVERRIDE_BOSS]['type'], 'drop_down')
        self.assertEqual(
            task.config_type[WeeklyBossDay.WEEKLY_OVERRIDE_DAYS]['options'],
            list(WeeklyBossDay.WEEKDAY_NAMES),
        )
        saved = {
            WeeklyBossDay.WEEKLY_OVERRIDE_ENABLED: True,
            WeeklyBossDay.WEEKLY_OVERRIDE_DAYS: ['Friday'],
            WeeklyBossDay.WEEKLY_OVERRIDE_BOSS: task.default_config[WeeklyBossDay.WEEKLY_OVERRIDE_BOSS],
            WeeklyBossDay.WEEKLY_OVERRIDE_RUNS: 3,
            WeeklyBossDay.WEEKLY_OVERRIDE_LEVEL: '80',
        }
        task.config = RuntimeTaskConfig(task.default_config, task.default_config)
        original = task.config
        with account_task_config(task, saved) as account_config:
            self.assertTrue(account_config[WeeklyBossDay.WEEKLY_OVERRIDE_ENABLED])
            self.assertEqual(account_config[WeeklyBossDay.WEEKLY_OVERRIDE_DAYS], ['Friday'])
        self.assertIs(task.config, original)


if __name__ == '__main__':
    unittest.main()
