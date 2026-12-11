import unittest
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

import win32api
import win32con
import win32gui
import win32process
from pywintypes import error as Win32Error

from ok import Box
from ok.task.exceptions import CaptureException, WaitFailedException

import src.task.MultiAccountDailyTask as multi_account_module
from src.task.BaseWWTask import LOGIN_TEXTS
from src.task.MultiAccountDailyTask import (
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

    def _restore_default_interaction(self):
        pass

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

    def test_window_info_extracts_handle_and_class_from_full_record(self):
        window_info = (101, "game.exe", 1920, 1080, 0, 0, "Login", "#32770", 1.0)

        self.assertEqual(
            MultiAccountDailyTask._window_handle_and_class(window_info),
            (101, "#32770"),
        )

    def test_window_info_accepts_legacy_handle_and_class_pair(self):
        self.assertEqual(
            MultiAccountDailyTask._window_handle_and_class((101, "#32770")),
            (101, "#32770"),
        )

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


class TestForegroundLoginClick(unittest.TestCase):
    def setUp(self):
        self.frame = object()
        self.login_button = Box(300, 220, 80, 20, name='登录')
        self.task = SimpleNamespace(
            hwnd=SimpleNamespace(hwnd=101, x=40, y=50, real_x_offset=12, real_y_offset=8, hwnds=[
                (99,),
                (102, 'game.exe', 800, 600, 40, 50, 'Login', '#32770', 1.0),
            ]),
            executor=SimpleNamespace(
                method=SimpleNamespace(name='ForegroundBitBlt'),
                next_frame=Mock(return_value=self.frame),
            ),
            log_info=Mock(),
            sleep=Mock(),
            ocr=Mock(return_value=[self.login_button]),
            box_of_screen=Mock(return_value=Box(240, 180, 320, 240)),
            _window_handle_and_class=MultiAccountDailyTask._window_handle_and_class,
        )
        self.task.find_boxes = MultiAccountDailyTask.find_boxes.__get__(self.task)
        self.point = (392, 288)
        self.mouse_event = Mock()
        self.set_position = Mock()
        self.foreground = Mock(return_value=102)
        self.hit = Mock(return_value=102)
        self.window_class = Mock(return_value='#32770')
        self.enterContext(patch.multiple(
            win32gui,
            IsWindow=Mock(return_value=True),
            GetForegroundWindow=self.foreground,
            GetClassName=self.window_class,
            WindowFromPoint=self.hit,
            IsChild=Mock(return_value=False),
        ))
        self.enterContext(patch.multiple(
            win32api,
            SetCursorPos=self.set_position,
            GetCursorPos=Mock(return_value=self.point),
            mouse_event=self.mouse_event,
        ))
        self.enterContext(patch.object(
            win32process, 'GetWindowThreadProcessId', return_value=(1, 2),
        ))

    def click_login(self):
        return MultiAccountDailyTask._click_foreground_login_window(self.task)

    def test_clicks_foreground_dialog_after_invalid_record(self):
        self.assertTrue(self.click_login())
        win32gui.IsWindow.assert_called_once_with(101)
        self.task.executor.next_frame.assert_called_once_with(time_out=1)
        self.task.ocr.assert_called_once_with(frame=self.frame)
        self.set_position.assert_called_once_with(self.point)
        self.assertEqual(self.mouse_event.call_args_list, [
            call(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0),
            call(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0),
        ])
        self.assertTrue(any('#32770 hwnd=102' in entry.args[0]
                            for entry in self.task.log_info.call_args_list))

    def test_skips_covered_dialog_or_other_foreground_window(self):
        self.hit.return_value = 200
        self.assertFalse(self.click_login())
        self.foreground.return_value = 200
        self.assertFalse(self.click_login())
        self.set_position.assert_not_called()
        self.mouse_event.assert_not_called()

    def test_cursor_move_failure_skips_click(self):
        self.set_position.side_effect = Win32Error(5, 'SetCursorPos', 'Access denied')
        self.assertFalse(self.click_login())
        self.mouse_event.assert_not_called()
        self.assertIn('hwnd=102', self.task.log_info.call_args.args[0])

    def test_foreground_change_after_cursor_move_skips_click(self):
        self.foreground.side_effect = [102, 102, 200]
        self.assertFalse(self.click_login())
        self.set_position.assert_called_once_with(self.point)
        self.mouse_event.assert_not_called()

    def test_agreement_dialog_never_receives_direct_click(self):
        self.window_class.return_value = 'CAgreementDlg'
        self.assertFalse(self.click_login())
        self.task.ocr.assert_not_called()
        self.set_position.assert_not_called()
        self.mouse_event.assert_not_called()

    def test_missing_or_ambiguous_login_button_skips_direct_click(self):
        for texts in (
            [],
            [Box(300, 220, 80, 20, name='Login help')],
            [Box(20, 20, 80, 20, name='登录')],
            [self.login_button, Box(300, 260, 80, 20, name='Log in')],
            [self.login_button, Box(300, 260, 80, 20, name='+86')],
        ):
            with self.subTest(texts=texts):
                self.task.ocr.return_value = texts
                self.assertFalse(self.click_login())
        self.set_position.assert_not_called()
        self.mouse_event.assert_not_called()

    def test_missing_foreground_frame_skips_direct_click(self):
        self.task.executor.next_frame.return_value = None
        self.assertFalse(self.click_login())
        self.task.ocr.assert_not_called()
        self.set_position.assert_not_called()
        self.mouse_event.assert_not_called()

    def test_foreground_capture_failure_continues_login_with_default_interaction(self):
        account = 'aa****01@example.com'
        login = Mock()
        self.task.executor.next_frame.side_effect = CaptureException('foreground capture unavailable')
        self.task.executor.get_task_by_class = Mock(return_value=None)
        self.task._login_combo = Mock(return_value=None)
        self.task._sync_account_selection_interaction = Mock()
        self.task.find_account_drop_down = Mock(return_value=None)
        self.task.do_find_account_drop_down = Mock(return_value=None)
        self.task.wait_until = Mock(return_value=account)
        self.task._detect_current_account_from_login = Mock(return_value=account)
        self.task._same_account = MultiAccountDailyTask._same_account.__get__(self.task)
        self.task._dump_windows = Mock()
        self.task._click_foreground_login_window = self.click_login
        self.task._restore_default_interaction = login.restore_default_interaction
        self.task.ensure_main = login.ensure_main
        self.task.tr = lambda message: message
        self.task.logged_in = True

        self.assertEqual(MultiAccountDailyTask._select_and_login_account(self.task), account)
        self.assertFalse(self.task.logged_in)
        self.assertEqual(login.mock_calls, [
            call.restore_default_interaction(),
            call.ensure_main(time_out=180),
            call.restore_default_interaction(),
        ])
        self.task.executor.next_frame.assert_called_once_with(time_out=1)
        self.task.ocr.assert_not_called()
        self.set_position.assert_not_called()
        self.mouse_event.assert_not_called()
        self.assertTrue(any('hwnd=102: foreground capture unavailable' in entry.args[0]
                            for entry in self.task.log_info.call_args_list))

    def test_cancel_releases_left_button(self):
        self.task.sleep.side_effect = RuntimeError('cancelled')
        with self.assertRaisesRegex(RuntimeError, 'cancelled'):
            self.click_login()
        self.mouse_event.assert_called_with(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)

    def test_child_session_skips_local_click_and_interaction_switch(self):
        self.task.hwnd = SimpleNamespace(is_child_session=True)
        self.assertFalse(self.click_login())
        MultiAccountDailyTask._sync_account_selection_interaction(self.task)
        self.foreground.assert_not_called()
        self.set_position.assert_not_called()
        self.mouse_event.assert_not_called()


class TestKeyboardFallback(unittest.TestCase):
    """测试键盘 fallback 的索引计算和选择逻辑"""

    def test_keyboard_selects_first_non_done_account(self):
        class AccountBox:
            def __init__(self, name):
                self.name = name

        class FakeTask:
            def __init__(self):
                self.done_set = {
                    normalize_account_name("aa****01@example.com"),
                }
                self.all_accounts = set()
                self.keys_sent = []

            _is_done = MultiAccountDailyTask._is_done

            def ocr(self, match=None):
                return [
                    AccountBox("aa****01@example.com"),
                    AccountBox("bb****02@example.com"),
                    AccountBox("cc****03@example.com.hk"),
                ]

            def info_set(self, *args):
                pass

            def send_key(self, key, after_sleep=0):
                self.keys_sent.append(key)

            def log_info(self, *args):
                pass

            def tr(self, message):
                return message

        task = FakeTask()
        selected = MultiAccountDailyTask._select_account_by_keyboard(task)

        self.assertEqual(selected, "bb****02@example.com")
        # bb 在索引 1（aa=0 已完成，跳过），所以按 1 次 down + enter
        self.assertEqual(task.keys_sent, ["down", "enter"])

    def test_keyboard_returns_none_when_all_done(self):
        class AccountBox:
            def __init__(self, name):
                self.name = name

        class FakeTask:
            def __init__(self):
                self.done_set = {
                    normalize_account_name("aa****01@example.com"),
                    normalize_account_name("bb****02@example.com"),
                    normalize_account_name("cc****03@example.com.hk"),
                }
                self.all_accounts = set()
                self.keys_sent = []

            _is_done = MultiAccountDailyTask._is_done

            def ocr(self, match=None):
                return [
                    AccountBox("aa****01@example.com"),
                    AccountBox("bb****02@example.com"),
                    AccountBox("cc****03@example.com.hk"),
                ]

            def info_set(self, *args):
                pass

            def send_key(self, key, after_sleep=0):
                self.keys_sent.append(key)

            def log_info(self, *args):
                pass

            def tr(self, message):
                return message

        task = FakeTask()
        selected = MultiAccountDailyTask._select_account_by_keyboard(task)

        self.assertIsNone(selected)
        self.assertEqual(task.keys_sent, [])

    def test_keyboard_handles_duplicate_entries_and_selects_first_non_done(self):
        class AccountBox:
            def __init__(self, name):
                self.name = name

        class FakeTask:
            def __init__(self):
                self.done_set = {
                    normalize_account_name("aa****01@example.com"),
                }
                self.all_accounts = set()
                self.keys_sent = []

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

            def send_key(self, key, after_sleep=0):
                self.keys_sent.append(key)

            def log_info(self, *args):
                pass

            def tr(self, message):
                return message

        task = FakeTask()
        selected = MultiAccountDailyTask._select_account_by_keyboard(task)

        self.assertEqual(selected, "bb****02@example.com")
        self.assertEqual(task.keys_sent, ["down", "down", "enter"])


class TestAdaptiveInteraction(unittest.TestCase):
    """测试前后台自适应交互切换"""

    def test_sync_foreground_switches_to_pydirect_once(self):
        """前台时切换到 PyDirect，连续调用不重复"""
        class FakeHwnd:
            def is_foreground(self):
                return True

        class FakeTask:
            def __init__(self):
                self.hwnd = FakeHwnd()
                self._account_selection_interaction = None
                self._original_windows_config = None
                self.capture_updates = []

            _ensure_account_selection_interaction = MultiAccountDailyTask._ensure_account_selection_interaction
            _sync_account_selection_interaction = MultiAccountDailyTask._sync_account_selection_interaction
            _is_game_foreground = MultiAccountDailyTask._is_game_foreground

            def update_capture(self, config):
                mode = config.get('windows', {}).get('interaction', 'unknown')
                self.capture_updates.append(mode)

            def log_info(self, *args):
                pass

            def tr(self, message):
                return message

        task = FakeTask()

        # 第一次调用：应切换到 PyDirect
        task._sync_account_selection_interaction()
        self.assertEqual(task.capture_updates, ['PyDirect'])
        self.assertEqual(task._account_selection_interaction, 'PyDirect')

        # 第二次调用：不应再切换（幂等）
        task._sync_account_selection_interaction()
        self.assertEqual(task.capture_updates, ['PyDirect'])  # 仍是 1 次

    def test_sync_background_switches_to_postmessage_once(self):
        """后台时切到 PostMessage，连续调用不重复"""
        class FakeHwnd:
            def is_foreground(self):
                return False

        class FakeTask:
            def __init__(self):
                self.hwnd = FakeHwnd()
                self._account_selection_interaction = None
                self._original_windows_config = None
                self.capture_updates = []

            _ensure_account_selection_interaction = MultiAccountDailyTask._ensure_account_selection_interaction
            _sync_account_selection_interaction = MultiAccountDailyTask._sync_account_selection_interaction
            _is_game_foreground = MultiAccountDailyTask._is_game_foreground

            def update_capture(self, config):
                mode = config.get('windows', {}).get('interaction', 'unknown')
                self.capture_updates.append(mode)

            def log_info(self, *args):
                pass

            def tr(self, message):
                return message

        task = FakeTask()

        # 后台：从未切换过，默认就是 PostMessage，不应触发 update_capture
        task._sync_account_selection_interaction()
        self.assertEqual(task.capture_updates, [])
        self.assertEqual(task._account_selection_interaction, 'PostMessage')

        task._sync_account_selection_interaction()
        self.assertEqual(task.capture_updates, [])  # 幂等，仍无调用

    def test_restore_default_clears_state(self):
        """_restore_default_interaction 恢复 PostMessage 并清空标记"""
        class FakeHwnd:
            def is_foreground(self):
                return True

        class FakeTask:
            def __init__(self):
                self.hwnd = FakeHwnd()
                self._account_selection_interaction = None
                self._original_windows_config = None
                self.capture_updates = []

            _ensure_account_selection_interaction = MultiAccountDailyTask._ensure_account_selection_interaction
            _restore_default_interaction = MultiAccountDailyTask._restore_default_interaction

            def update_capture(self, config):
                mode = config.get('windows', {}).get('interaction', 'unknown')
                self.capture_updates.append(mode)

            def log_info(self, *args):
                pass

            def tr(self, message):
                return message

        task = FakeTask()

        # 先切换到 PyDirect
        task._ensure_account_selection_interaction('PyDirect')
        self.assertEqual(task._account_selection_interaction, 'PyDirect')

        # 恢复默认
        task._restore_default_interaction()
        self.assertEqual(task.capture_updates, ['PyDirect', 'PostMessage'])
        self.assertIsNone(task._account_selection_interaction)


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
            _sync_account_selection_interaction = lambda self: None
            _select_account_by_keyboard = lambda self: None
            _restore_default_interaction = lambda self: None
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
            _sync_account_selection_interaction = lambda self: None
            _select_account_by_keyboard = lambda self: None
            _restore_default_interaction = lambda self: None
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


if __name__ == "__main__":
    unittest.main()
