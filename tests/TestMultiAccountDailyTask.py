import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ok import Box
from ok.task.exceptions import WaitFailedException

import src.task.MultiAccountDailyTask as multi_account_module
from src.task.BaseWWTask import BaseWWTask, LOGIN_TEXTS
from src.task.MultiAccountDailyTask import (
    CONTINUE_PROMPT_PATTERN,
    MultiAccountDailyTask,
    account_pattern,
    normalize_account_name,
)


class FakeComboTask:
    """只提供 ComboBox 选号路径用到的方法；ocr/click 被调用即失败，确保不会走 OCR 点击。"""

    class FakeExecutor:
        def get_task_by_class(self, task_class):
            return None

    executor = FakeExecutor()
    _is_done = MultiAccountDailyTask._is_done
    _select_account_by_combo = MultiAccountDailyTask._select_account_by_combo

    def __init__(self, done=()):
        self.done_set = {normalize_account_name(name) for name in done}
        self.all_accounts = set()

    def _login_combo(self):
        return 1

    def ocr(self, *args, **kwargs):
        raise AssertionError('ComboBox path must not use OCR')

    def click(self, *args, **kwargs):
        raise AssertionError('ComboBox path must not click account items')

    def info_set(self, *args):
        pass

    def log_info(self, *args):
        pass

    def tr(self, message):
        return message


class TestMultiAccountDailyTask(unittest.TestCase):

    def test_account_dropdown_accepts_multiple_login_text_matches(self):
        account_box = object()

        class FakeTask:
            def ocr(self):
                return []

            def find_boxes(self, texts, match):
                if match == account_pattern:
                    return [account_box]
                if match == LOGIN_TEXTS:
                    return [object(), object()]
                return []

        self.assertIs(MultiAccountDailyTask.do_find_account_drop_down(FakeTask()), account_box)

    def test_account_name_normalization_groups_common_ocr_variants(self):
        self.assertEqual(
            normalize_account_name("cc****33@demo.com.hk"),
            normalize_account_name("cc****33@dem0.com.hk"),
        )
        self.assertEqual(
            normalize_account_name("bb****02@example.com"),
            normalize_account_name("bb****02@example.con"),
        )

    def test_click_account_list_selects_visible_third_account_after_first_two_are_done(self):
        class AccountBox:
            def __init__(self, name):
                self.name = name

        class FakeTask:
            def __init__(self):
                self.done_set = {
                    normalize_account_name("aa****01@example.com"),
                    normalize_account_name("bb****02@example.com"),
                }
                self.all_accounts = set()
                self.clicked = []

            _is_done = MultiAccountDailyTask._is_done

            def ocr(self, match=None):
                return [
                    AccountBox("aa****01@example.com"),
                    AccountBox("aa****01@example.com"),
                    AccountBox("bb****02@example.com"),
                    AccountBox("cc****03@example.com.hk"),
                ]

            def info_set(self, *args):
                pass

            def click(self, account, down_time=0, after_sleep=0):
                self.clicked.append(account.name)

            def sleep(self, seconds):
                pass

            def log_info(self, *args):
                pass

            def tr(self, message):
                return message

        task = FakeTask()

        selected = MultiAccountDailyTask._click_account_in_list(task)

        self.assertEqual(selected, "cc****03@example.com.hk")
        self.assertEqual(task.clicked, ["cc****03@example.com.hk"])

    def test_combo_selection_picks_first_undone_account_including_unmasked_names(self):
        selected = []
        items = ["aa****01@example.com", "Display Name", "bb****02@example.com"]
        with patch.object(multi_account_module, 'combo_items', return_value=items), \
                patch.object(multi_account_module, 'select_combo_item',
                             side_effect=lambda combo, index: selected.append(index) or True):
            task = FakeComboTask(done=["aa****01@example.com"])
            account = MultiAccountDailyTask._select_account_by_combo(task, 1)

        self.assertEqual(account, "Display Name")
        self.assertEqual(selected, [1])
        self.assertEqual(task.all_accounts, {normalize_account_name(name) for name in items})

    def test_combo_selection_returns_none_when_every_account_is_done(self):
        items = ["aa****01@example.com", "Display Name"]
        with patch.object(multi_account_module, 'combo_items', return_value=items), \
                patch.object(multi_account_module, 'select_combo_item') as select:
            account = MultiAccountDailyTask._select_account_by_combo(FakeComboTask(done=items), 1)

        self.assertIsNone(account)
        select.assert_not_called()

    def test_combo_selection_raises_when_selection_does_not_stick(self):
        with patch.object(multi_account_module, 'combo_items', return_value=["aa****01@example.com"]), \
                patch.object(multi_account_module, 'select_combo_item', return_value=False):
            with self.assertRaises(Exception):
                MultiAccountDailyTask._select_account_by_combo(FakeComboTask(), 1)

    def test_select_and_login_ends_sweep_through_combo_without_ocr(self):
        with patch.object(multi_account_module, 'combo_items', return_value=["aa****01@example.com"]):
            task = FakeComboTask(done=["aa****01@example.com"])
            self.assertIsNone(MultiAccountDailyTask._select_and_login_account(task))

    def test_detect_current_account_prefers_combo_selection(self):
        with patch.object(multi_account_module, 'combo_selected_item', return_value="Display Name"):
            account = MultiAccountDailyTask._detect_current_account_from_login(FakeComboTask())

        self.assertEqual(account, "Display Name")


class TestKeyboardFallback(unittest.TestCase):
    accounts = ('aa****01@example.com', 'bb****02@example.com', 'cc****03@example.com.hk')

    def make_task(self, visible, done):
        task = SimpleNamespace(
            done_set={normalize_account_name(name) for name in done},
            all_accounts=set(),
            ocr=Mock(return_value=[SimpleNamespace(name=name) for name in visible]),
            send_key=Mock(),
            log_info=Mock(),
            tr=lambda message: message,
        )
        task._is_done = MultiAccountDailyTask._is_done.__get__(task)
        return task

    def test_keyboard_selects_first_non_done_account(self):
        first, second, _ = self.accounts
        task = self.make_task(self.accounts, done=[first])

        self.assertEqual(MultiAccountDailyTask._select_account_by_keyboard(task), second)
        self.assertEqual([entry.args[0] for entry in task.send_key.call_args_list], ['down', 'enter'])

    def test_keyboard_returns_none_when_all_done(self):
        task = self.make_task(self.accounts, done=self.accounts)

        self.assertIsNone(MultiAccountDailyTask._select_account_by_keyboard(task))
        task.send_key.assert_not_called()

    def test_keyboard_handles_duplicate_entries_and_selects_first_non_done(self):
        first, second, _ = self.accounts
        task = self.make_task((first, *self.accounts), done=[first])

        self.assertEqual(MultiAccountDailyTask._select_account_by_keyboard(task), second)
        self.assertEqual([entry.args[0] for entry in task.send_key.call_args_list], ['down', 'down', 'enter'])


class TestAccountSweep(unittest.TestCase):
    def test_selection_ends_the_sweep_once_every_detected_account_is_done(self):
        class AccountBox:
            def __init__(self, name):
                self.name = name

        class FakeExecutor:
            def get_task_by_class(self, task_class):
                return None

        class FakeTask:
            executor = FakeExecutor()

            def __init__(self):
                self.done_set = {normalize_account_name("aa****01@example.com")}
                self.all_accounts = set()
                self.clicked = []
                self.logs = []

            _is_done = MultiAccountDailyTask._is_done
            _login_combo = lambda self: None
            _select_account_by_keyboard = lambda self: None
            _click_account_in_list = MultiAccountDailyTask._click_account_in_list

            def ocr(self, match=None):
                return [AccountBox("aa****01@example.com")]

            def info_set(self, *args):
                pass

            def click(self, account, **kwargs):
                self.clicked.append(account.name)

            def log_info(self, *args):
                self.logs.append(args)

            def tr(self, message):
                return message

            def sleep(self, *args):
                pass

            def find_account_drop_down(self):
                return AccountBox("dropdown")

            def do_find_account_drop_down(self):
                return None

            def wait_until(self, condition, time_out=0, raise_if_not_found=False, **_kwargs):
                value = condition()
                if not value and raise_if_not_found:
                    raise WaitFailedException()
                return value

        task = FakeTask()

        self.assertIsNone(MultiAccountDailyTask._select_and_login_account(task))
        self.assertEqual(task.clicked, ["dropdown"])

    def test_selection_still_fails_when_no_account_is_readable(self):
        class FakeExecutor:
            def get_task_by_class(self, task_class):
                return None

        class FakeTask:
            executor = FakeExecutor()

            def __init__(self):
                self.done_set = set()
                self.all_accounts = set()
                self.clicked = []

            _is_done = MultiAccountDailyTask._is_done
            _login_combo = lambda self: None
            _select_account_by_keyboard = lambda self: None
            _click_account_in_list = MultiAccountDailyTask._click_account_in_list

            def ocr(self, match=None):
                return []

            def info_set(self, *args):
                pass

            def click(self, account, **kwargs):
                self.clicked.append(account)

            def log_info(self, *args):
                pass

            def tr(self, message):
                return message

            def sleep(self, *args):
                pass

            def find_account_drop_down(self):
                return object()

            def do_find_account_drop_down(self):
                return None

            def wait_until(self, condition, time_out=0, raise_if_not_found=False, **_kwargs):
                value = condition()
                if not value and raise_if_not_found:
                    raise WaitFailedException()
                return value

        with self.assertRaises(WaitFailedException):
            MultiAccountDailyTask._select_and_login_account(FakeTask())


class TestLoginAfterSelection(unittest.TestCase):
    account = 'aa****01@example.com'

    def make_task(self, child_session):
        task = Mock()
        task.hwnd = SimpleNamespace(is_child_session=child_session, hwnd=101)
        task.executor.get_task_by_class = Mock(return_value=None)
        task._login_combo = Mock(return_value=None)
        task.find_account_drop_down = Mock(return_value=None)
        task.do_find_account_drop_down = Mock(return_value=None)
        task.wait_until = Mock(return_value=self.account)
        task._detect_current_account_from_login = Mock(return_value=self.account)
        task._same_account = MultiAccountDailyTask._same_account.__get__(task)
        task.tr = lambda message: message
        task.logged_in = True
        return task

    def test_desktop_session_clicks_login_before_waiting_for_main(self):
        task = self.make_task(child_session=False)

        self.assertEqual(MultiAccountDailyTask._select_and_login_account(task), self.account)

        task._click_login_button.assert_called_once_with()
        task.ensure_main.assert_called_once_with(time_out=180)
        self.assertFalse(task.logged_in)
        task.update_capture.assert_not_called()

    def test_child_session_leaves_login_to_ensure_main(self):
        task = self.make_task(child_session=True)

        self.assertEqual(MultiAccountDailyTask._select_and_login_account(task), self.account)

        task._click_login_button.assert_not_called()
        task.ensure_main.assert_called_once_with(time_out=180)
        task.update_capture.assert_not_called()

    def test_child_session_skips_host_combo_lookup(self):
        task = SimpleNamespace(hwnd=SimpleNamespace(is_child_session=True, hwnd=101))
        with patch.object(multi_account_module, 'find_login_combo') as find_combo:
            self.assertIsNone(MultiAccountDailyTask._login_combo(task))
        find_combo.assert_not_called()

    def test_login_button_click_uses_ocr_match_or_center_fallback(self):
        task = Mock()
        login = Box(900, 560, 120, 40, name='登录')
        task.find_boxes.return_value = [login]
        MultiAccountDailyTask._click_login_button(task)
        task.click.assert_called_once_with([login], after_sleep=3)
        task.click_relative.assert_not_called()

        task = Mock()
        task.find_boxes.return_value = []
        MultiAccountDailyTask._click_login_button(task)
        task.click.assert_not_called()
        task.click_relative.assert_called_once_with(0.5, 0.568, hcenter=True, vcenter=True, after_sleep=3)


class TestSwitchToLogin(unittest.TestCase):
    def make_task(self):
        task = object.__new__(MultiAccountDailyTask)
        task.tr = lambda message: message
        task.log_info = Mock()
        task.find_one = Mock(return_value=None)
        task.handle_monthly_card = Mock(return_value=False)
        task.send_key = Mock()
        task.wait_feature = Mock(return_value=Box(1738, 998, 75, 47, name='esc_setting'))
        task.in_team_and_world = Mock(return_value=True)
        task._login_combo = Mock(return_value=None)
        task.do_find_account_drop_down = Mock(return_value=None)
        task.box_of_screen = Mock(return_value=Box(352, 738, 896, 126, name='continue_prompt'))
        task.ocr = Mock(return_value=[])
        task.click = Mock()
        task.wait_in_team_and_world = Mock(return_value=True)
        task.click_relative = Mock()
        task.click_confirm = Mock(return_value=True)
        task._wait_for_login_screen = Mock()
        return task

    def test_switch_to_login_skips_esc_when_menu_is_already_open(self):
        task = self.make_task()
        task.find_one.return_value = Box(1738, 998, 75, 47, name='esc_setting')

        task._switch_to_login()

        task.send_key.assert_not_called()
        task.wait_feature.assert_not_called()
        task.click_relative.assert_called_once_with(0.04, 0.96, after_sleep=1)
        task.click_confirm.assert_called_once_with(timeout=10)
        task._wait_for_login_screen.assert_called_once_with()

    def test_switch_to_login_clears_late_monthly_card_and_retries_esc(self):
        task = self.make_task()
        # Monthly card appears right after the first ESC; cleared before retry.
        task.handle_monthly_card.side_effect = [False, True, False]
        task.wait_feature.side_effect = [None, Box(1738, 998, 75, 47, name='esc_setting')]

        task._switch_to_login()

        self.assertEqual(task.send_key.call_count, 2)
        self.assertEqual(task.handle_monthly_card.call_count, 3)
        task.click_relative.assert_called_once_with(0.04, 0.96, after_sleep=1)
        task.click_confirm.assert_called_once_with(timeout=10)
        task._wait_for_login_screen.assert_called_once_with()
        task.wait_in_team_and_world.assert_not_called()

    def test_switch_to_login_dismisses_continue_prompt_overlay_and_retries_esc(self):
        task = self.make_task()
        prompt = Box(720, 780, 160, 28, name='点击空白处继续')
        task.wait_feature.side_effect = [None, Box(1738, 998, 75, 47, name='esc_setting')]
        task.in_team_and_world.return_value = False
        task.ocr.return_value = [prompt]

        task._switch_to_login()

        task.box_of_screen.assert_called_once_with(
            0.22, 0.82, 0.78, 0.96, hcenter=True, vcenter=True, name='continue_prompt',
        )
        task.ocr.assert_called_once_with(
            box=task.box_of_screen.return_value, match=CONTINUE_PROMPT_PATTERN,
        )
        task.click.assert_called_once_with(prompt, after_sleep=1)
        task.wait_in_team_and_world.assert_called_once_with(time_out=10, raise_if_not_found=False)
        self.assertEqual(task.send_key.call_count, 2)
        task.click_relative.assert_called_once_with(0.04, 0.96, after_sleep=1)
        task._wait_for_login_screen.assert_called_once_with()

    def test_switch_to_login_retries_after_transient_ocr_miss_and_backs_out(self):
        task = self.make_task()
        prompt = Box(720, 780, 160, 28, name='点击空白处继续')
        # First fallback misses OCR and wait_in_team_and_world returns False; second catches prompt.
        task.wait_feature.side_effect = [None, None, Box(1738, 998, 75, 47, name='esc_setting')]
        task.in_team_and_world.return_value = False
        task.ocr.side_effect = [[], [prompt]]
        task.wait_in_team_and_world.side_effect = [False, True]

        task._switch_to_login()

        self.assertEqual(task.send_key.call_count, 3)
        task.wait_in_team_and_world.assert_any_call(time_out=10, raise_if_not_found=False, esc=True)
        task.click.assert_called_once_with(prompt, after_sleep=1)
        task.click_relative.assert_called_once_with(0.04, 0.96, after_sleep=1)

    def test_switch_to_login_skips_logout_click_when_already_at_login_screen(self):
        task = self.make_task()
        task.wait_feature.return_value = None
        task.in_team_and_world.return_value = False
        task.do_find_account_drop_down.return_value = Box(400, 430, 200, 30, name='137****2649')

        task._switch_to_login()

        task.click_relative.assert_not_called()
        task.click_confirm.assert_not_called()
        task._wait_for_login_screen.assert_called_once_with()

    def test_switch_to_login_retries_logout_click_when_confirm_misses_with_menu_open(self):
        task = self.make_task()
        esc_box = Box(1738, 998, 75, 47, name='esc_setting')
        # Not open initially, still visible after first missed logout click.
        task.find_one.side_effect = [None, esc_box]
        task.click_confirm.side_effect = [False, True]

        task._switch_to_login()

        self.assertEqual(task.click_relative.call_count, 2)
        self.assertEqual(task.click_confirm.call_count, 2)
        task._wait_for_login_screen.assert_called_once_with()

    def test_switch_to_login_fails_fast_when_confirm_keeps_failing_with_menu_open(self):
        task = self.make_task()
        esc_box = Box(1738, 998, 75, 47, name='esc_setting')
        task.find_one.side_effect = [None, esc_box, esc_box]
        task.click_confirm.return_value = False

        with self.assertRaises(WaitFailedException):
            task._switch_to_login()

        self.assertEqual(task.click_relative.call_count, 2)
        task._wait_for_login_screen.assert_not_called()

    def test_switch_to_login_fails_without_blind_logout_click_when_esc_never_opens(self):
        task = self.make_task()
        task.wait_feature.return_value = None

        with self.assertRaises(WaitFailedException):
            task._switch_to_login()

        self.assertEqual(task.send_key.call_count, 3)
        task.click_relative.assert_not_called()
        task.click_confirm.assert_not_called()
        task._wait_for_login_screen.assert_not_called()

    def test_continue_prompt_pattern_matches_localized_reward_prompts(self):
        for text in ('点击空白处继续', '点击任意空白处继续', '点击空白处关闭',
                     '點擊空白處繼續', '點擊任意空白處關閉',
                     'Click anywhere to continue', 'Tap anywhere to continue',
                     'Tap blank area to close', 'Click to Continue'):
            with self.subTest(text=text):
                self.assertRegex(text, CONTINUE_PROMPT_PATTERN)
        for text in ('获得', 'x90', '登录', '点击连接'):
            with self.subTest(text=text):
                self.assertNotRegex(text, CONTINUE_PROMPT_PATTERN)

    def test_click_confirm_forwards_timeout_argument(self):
        task = Mock()
        task.wait_click_feature.side_effect = [True, False]

        self.assertTrue(BaseWWTask.click_confirm(task, timeout=10))
        self.assertFalse(BaseWWTask.click_confirm(task))
        task.wait_click_feature.assert_any_call(
            ['confirm_btn_hcenter_vcenter', 'confirm_btn_highlight_hcenter_vcenter'],
            relative_x=-1,
            raise_if_not_found=False,
            threshold=0.6,
            time_out=10,
        )
        task.wait_click_feature.assert_any_call(
            ['confirm_btn_hcenter_vcenter', 'confirm_btn_highlight_hcenter_vcenter'],
            relative_x=-1,
            raise_if_not_found=False,
            threshold=0.6,
            time_out=1,
        )


if __name__ == "__main__":
    unittest.main()
