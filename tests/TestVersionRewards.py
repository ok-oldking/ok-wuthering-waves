import unittest
from unittest.mock import Mock, call, patch

from ok import Box, TaskDisabledException, og
from src.task.DailyTask import CLAIM_VERSION_REWARDS, DailyTask
from src.task.WWOneTimeTask import WWOneTimeTask


def text(label, x, y):
    return Box(x - 38, y - 12, 76, 24, name=label)


HEADER = text('推荐活动', 159, 68)
GIFT = text('旷野赠礼', 223, 734)
TITLE = text('旷野赠礼', 1779, 172)
AVAILABLE = text('可领取', 1141, 587)
LOCKED = text('待签到', 1351, 588)


class TestVersionRewards(unittest.TestCase):
    def setUp(self):
        executor = Mock()
        executor.method.width, executor.method.height = 1920, 1080
        executor.device_manager.supported_ratio = 16 / 9
        executor.global_config.get_config.return_value = {}
        self.task = task = DailyTask(executor, None)
        task.config = {}
        for name in ('click', 'ocr', 'send_key', 'back', 'ensure_main', 'info_set', 'log_info', 'log_warning',
                     'leave_realm_after_login', 'redeem_codes_once', 'sleep', 'claim_daily', 'claim_battle_pass'):
            setattr(task, name, Mock())
        task.calculate_color_percentage = Mock(return_value=0)
        task.open_daily = Mock(return_value=(180, True))

    def run_daily(self):
        with patch.object(WWOneTimeTask, 'run'), patch.object(og, 'my_app', Mock()):
            self.task.run()

    def test_default_and_existing_configs_check_every_start_even_if_daily_is_complete(self):
        task = self.task
        self.assertIs(task.default_config[CLAIM_VERSION_REWARDS], True)
        task.claim_mail = Mock()
        task.ocr.side_effect = [[HEADER, GIFT], [TITLE, AVAILABLE, LOCKED], [text('获得', 960, 277)],
                                [HEADER, GIFT], [TITLE, text('已领取', 1141, 587), LOCKED]]
        self.run_daily()
        self.run_daily()
        self.assertEqual(task.send_key.call_count, 2)
        self.assertEqual([c.args[0].name for c in task.click.call_args_list], ['旷野赠礼', '可领取', '旷野赠礼'])
        task.back.assert_called_once()
        self.assertEqual(task.claim_mail.call_args_list, [call(only_if_new=True)] * 2)
        self.assertEqual(task.open_daily.call_count, 2)

    def test_disabled_preserves_regular_mail_after_daily(self):
        task = self.task
        task.config[CLAIM_VERSION_REWARDS] = False
        order = Mock()
        task.claim_mail = order.mail
        task.claim_daily = order.daily
        self.run_daily()
        task.send_key.assert_not_called()
        task.ocr.assert_not_called()
        self.assertEqual(order.mock_calls, [call.daily(), call.mail()])

    def test_no_gift_or_wrong_menu_continues_daily(self):
        task = self.task
        task.ocr.side_effect = [[], [HEADER, text('命运赠礼', 467, 898)], [GIFT, AVAILABLE]]
        for _ in range(3):
            self.run_daily()
        task.click.assert_not_called()
        self.assertEqual(task.open_daily.call_count, 3)

    def test_skips_stale_page_locked_preview_and_descriptive_text(self):
        task = self.task
        for screen in ([AVAILABLE, LOCKED], [TITLE, LOCKED], [TITLE, text('奖励预览', 1650, 990)],
                       [TITLE, text('可领取星声、贝币等奖励。', 1620, 985)], [TITLE, AVAILABLE],
                       [TITLE, text('购买后领取', 1650, 685), text('领取', 1676, 988)],
                       [TITLE, text('前往领取', 1676, 988)]):
            task.ocr.return_value = screen
            task.claim_event_gift(GIFT.name)
        task.click.assert_not_called()

    def test_second_page_standalone_gift_stops_on_unknown_dialog(self):
        task = self.task
        gift = text('版本赠礼', 224, 472)
        task.claim_mail = Mock()
        task.ocr.side_effect = [[HEADER], [HEADER, gift, GIFT],
                                [text(gift.name, 1779, 172), text('免费领取', 1676, 988)], []]
        task.calculate_color_percentage.return_value = 0.6
        task.claim_version_rewards()
        self.assertEqual([c.args[0].name for c in task.click.call_args_list[1:]], [gift.name, '免费领取'])
        task.back.assert_not_called()
        task.ensure_main.assert_called_once()
        task.claim_mail.assert_called_once_with(only_if_new=True)

    def test_ocr_error_recovers_but_cancellation_stops_input(self):
        task = self.task
        task.ocr.side_effect = RuntimeError('unavailable')
        self.run_daily()
        task.open_daily.assert_called_once()
        task.ensure_main.reset_mock()
        task.ocr.side_effect = TaskDisabledException()
        with self.assertRaises(TaskDisabledException):
            task.claim_version_rewards()
        task.ensure_main.assert_not_called()

    def test_envelope_badge_and_claim_all_required_for_early_mail(self):
        task = self.task
        button = text('全部领取', 264, 991)
        task.ocr.return_value = [button]
        task.calculate_color_percentage.side_effect = [0.8, 0.3, 1, 0.8, 0]
        task.claim_mail(only_if_new=True)
        task.claim_mail(only_if_new=True)
        self.assertEqual([c.args[0] for c in task.click.call_args_list], [0.573, button])
        self.assertTrue(task.ocr.call_args.kwargs['match'].fullmatch(button.name))
        self.assertFalse(task.ocr.call_args.kwargs['match'].fullmatch('删除已读'))

    def test_legacy_mail_slot_and_missing_button(self):
        task = self.task
        task.calculate_color_percentage.side_effect = [0, 0.8]
        task.ocr.return_value = []
        task.claim_mail()
        self.assertEqual([c.args[0] for c in task.click.call_args_list], [0.64])
        task.ensure_main.assert_called_once()
