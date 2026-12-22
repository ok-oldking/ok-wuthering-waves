import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ok import Box, CannotFindException, find_boxes_by_name
from ok.core.events import communicate
from ok.task.exceptions import TaskDisabledException
from ok.task.TaskExecutor import TaskExecutor
from src.Labels import Labels
from src.task.BaseWWTask import BaseWWTask, CONNECT_TEXT, LOGIN_CLICK_SETTLE_TIME, LOGIN_TEXTS, LOGIN_TIMEOUT



class TextBox:
    def __init__(self, name):
        self.name = name


class FakeLoginTask:
    """Drives BaseWWTask.wait_login with scripted OCR frames.

    Each entry in frames is the list of TextBox returned by one ocr() call,
    so a frame sequence like [[login], []] simulates a login button that
    disappears while the game's own auto login is running (#1356).
    """

    def __init__(self, frames):
        self.frames = list(frames)
        self.logged_in = False
        self.debug = False
        self.clicked = []
        self.slept = []
        self.executor = Mock()
        self.executor.device_manager.get_preferred_device.return_value = {'device': 'windows'}
        self.executor.device_manager.hwnd_window.capture_target_signature = (42,)

    def in_team_and_world(self):
        return False

    def handle_monthly_card(self):
        return False

    def find_one(self, *args, **kwargs):
        return None

    def box_of_screen(self, *args, **kwargs):
        return args

    def ocr(self, log=False):
        return self.frames.pop(0) if self.frames else []

    def find_boxes(self, texts, boundary=None, match=None):
        if not texts:
            return None
        if match == LOGIN_TEXTS:
            return [b for b in texts
                    if 'log' in b.name.lower() or '登录' in b.name or '登入' in b.name] or None
        if match == "+86":
            return [b for b in texts if '+86' in b.name] or None
        return find_boxes_by_name(texts, match) if match else None

    def click(self, target, after_sleep=0):
        self.clicked.append([b.name for b in target])
        return True

    def sleep(self, timeout):
        self.slept.append(timeout)

    def log_info(self, *args, **kwargs):
        pass

    def tr(self, message):
        return message

    def log_debug(self, *args, **kwargs):
        pass


class TestWaitLogin(unittest.TestCase):

    def test_download_does_not_send_escape_or_click_login(self):
        for text in ('正在下载：6.03M/12.01M', '正在下載：', 'Downloading resources',
                     '正在编译着色器 3%', 'Compiling shaders'):
            with self.subTest(text=text):
                task = FakeLoginTask([[TextBox(text), TextBox('登入')]])
                task.wait_login = lambda: BaseWWTask.wait_login(task)
                task.back = Mock()
                self.assertFalse(BaseWWTask.is_main(task))
                task.back.assert_not_called()
                self.assertFalse(task.clicked)
                self.assertTrue(task.slept)

    @patch('src.task.BaseWWTask.wait_for_update_restart')
    def test_restart_requires_confirm_and_reuses_old_window_identity(self, restart):
        dialog = TextBox('更新完成，游戏即将重启。')
        task = FakeLoginTask([[dialog], [dialog, TextBox('确认'), TextBox('正在下载：11.06G/11.06G')]])
        self.assertFalse(BaseWWTask.wait_login(task))
        self.assertTrue(task.login_screen_visible)
        restart.assert_not_called()
        self.assertFalse(BaseWWTask.wait_login(task))
        restart.assert_called_once_with(task, 42)
        self.assertEqual(task.clicked, [['确认']])
        self.assertFalse(task.slept)

    @patch('src.task.BaseWWTask.wait_for_update_restart')
    def test_window_lost_during_update_without_prompt(self, restart):
        task = FakeLoginTask([[TextBox('正在下载：1.01G/11.06G')]])
        self.assertFalse(BaseWWTask.wait_login(task))
        task.executor.device_manager.hwnd_window.capture_target_signature = (0,)
        self.assertFalse(BaseWWTask.is_main(task))
        restart.assert_called_once_with(task, 42)
        self.assertFalse(task.clicked)

    @patch('src.task.BaseWWTask.wait_for_update_restart', return_value=False)
    def test_failed_restart_reports_login_timeout_once(self, restart):
        task = FakeLoginTask([[TextBox('The game will restart'), TextBox('Confirm')]])
        task.executor.current_task.exit_after_task = True
        with self.assertRaises(CannotFindException):
            BaseWWTask.wait_login(task)
        restart.assert_called_once_with(task, 42)
        task.executor.submit.assert_called_once_with(communicate.quit.emit, name='quit after login timeout')

    def timed_login(self, frames):
        # Exercise the framework's real timeout and logging behavior with a fake clock.
        task = FakeLoginTask(frames)
        task.info_set = Mock()
        task.is_main = lambda esc: BaseWWTask.is_main(task, esc)
        task.wait_login = lambda: BaseWWTask.wait_login(task)
        task.in_realm = lambda: False
        task.in_team_and_world = lambda: not task.frames
        task.executor.exit_event.is_set.return_value = False
        task.executor.wait_until_settle_time = 0
        task.executor.current_task.exit_after_task = True
        task.wait_until = lambda *args, **kwargs: TaskExecutor.wait_condition(task.executor, *args, **kwargs)
        self.now = 0

        def advance():
            self.now += LOGIN_TIMEOUT // 2

        task.executor.next_frame.side_effect = advance
        clock = Mock()
        clock.time.side_effect = clock.monotonic.side_effect = lambda: self.now
        self.enterContext(patch('ok.task.TaskExecutor.time', clock))
        self.enterContext(patch('src.task.BaseWWTask.time', clock))
        return task

    @patch('src.task.BaseWWTask.wait_for_update_restart')
    def test_multi_hour_update_then_restart_and_login_without_timeout_log(self, restart):
        # The displayed totals can stay identical while the game processes more files.
        progress = [TextBox('正在下载：11.06G/11.06G')]
        task = self.timed_login([progress] * 48 + [
            [TextBox('更新完成，游戏即将重启。'), TextBox('确认')],
            [TextBox('正在编译着色器12%')],
        ])
        with patch('ok.task.TaskExecutor.logger') as logger:
            BaseWWTask.ensure_main(task)
        self.assertGreater(self.now, 4 * 3600)
        self.assertTrue(task.logged_in)
        self.assertEqual(task.clicked, [['确认']])
        restart.assert_called_once_with(task, 42)
        task.executor.submit.assert_not_called()
        self.assertNotIn('timeout', str(logger.info.call_args_list))

    def test_update_error_over_progress_does_not_renew_login_forever(self):
        progress = [TextBox('Downloading resources')]
        failed = [*progress, TextBox('Download failed')]
        task = self.timed_login([progress] * 48 + [failed] * 10)
        with self.assertRaises(CannotFindException):
            BaseWWTask.ensure_main(task)
        self.assertGreater(self.now, 4 * 3600)
        self.assertTrue(task.frames)
        task.executor.submit.assert_called_once_with(communicate.quit.emit, name='quit after login timeout')

    def test_stale_update_does_not_extend_ordinary_login(self):
        phone = [TextBox('登录'), TextBox('+86 手机号')]
        task = self.timed_login([[TextBox('正在下载')]] + [phone] * 10)
        with self.assertRaisesRegex(CannotFindException, 'Timed out on the game login screen'):
            BaseWWTask.ensure_main(task)
        self.assertLessEqual(self.now, 2 * LOGIN_TIMEOUT)
        self.assertFalse(task.clicked)

    def test_update_wait_remains_cancellable(self):
        task = self.timed_login([[TextBox('正在下载')]] * 3)
        task.executor.next_frame.side_effect = [None, TaskDisabledException()]
        with self.assertRaises(TaskDisabledException):
            BaseWWTask.ensure_main(task)
        task.executor.submit.assert_not_called()
        self.assertFalse(task.clicked)

    def test_transient_login_button_is_not_clicked(self):
        # Global server auto login: the login button disappears by itself,
        # clicking it would pop up the account/password dialog (#1356).
        task = FakeLoginTask(frames=[[TextBox('Log In')], []])

        result = BaseWWTask.wait_login(task)

        self.assertFalse(result)
        self.assertEqual(task.clicked, [])
        self.assertEqual(task.slept, [LOGIN_CLICK_SETTLE_TIME])

    def test_persistent_login_button_is_clicked(self):
        # No saved credentials: the login button stays, so it must be clicked.
        task = FakeLoginTask(frames=[[TextBox('Log In')], [TextBox('Log In')]])

        result = BaseWWTask.wait_login(task)

        self.assertFalse(result)
        self.assertEqual(task.clicked, [['Log In']])

    def test_no_click_and_no_settle_when_phone_login_is_already_shown(self):
        # +86 phone login present on the first frame: the pre-existing guard
        # must skip both the click and the settle wait entirely.
        task = FakeLoginTask(frames=[[TextBox('登录'), TextBox('+86 手机号')]])

        result = BaseWWTask.wait_login(task)

        self.assertFalse(result)
        self.assertEqual(task.clicked, [])
        self.assertEqual(task.slept, [])

    def test_no_click_when_phone_login_appears_after_settle(self):
        # CN phone-number login screen (+86) must never be auto clicked,
        # even when it only shows up on the confirmation frame.
        task = FakeLoginTask(frames=[[TextBox('登录')],
                                     [TextBox('登录'), TextBox('+86 手机号')]])

        result = BaseWWTask.wait_login(task)

        self.assertFalse(result)
        self.assertEqual(task.clicked, [])

    def switch_screen(self, text, top=950):
        # Synthetic OCR at 1920x1080. Keep the real team checks, region filtering and text matching.
        task = FakeLoginTask(frames=[[Box(880, top, 160, 32, name=text)]])
        task.in_team = lambda: BaseWWTask.in_team(task)
        task.in_team_and_world = lambda: BaseWWTask.in_team_and_world(task)
        task.find_one = lambda label, **kwargs: True if label == Labels.switch_account else None
        task.executor = SimpleNamespace(method=SimpleNamespace(width=1920, height=1080))
        task.out_of_ratio = lambda: False
        task.get_box_by_name = lambda name: Box(1400, 780, 520, 300, name=name)
        task.box_of_screen = BaseWWTask.box_of_screen.__get__(task)
        task.find_boxes = BaseWWTask.find_boxes.__get__(task)
        task.wait_login = lambda: BaseWWTask.wait_login(task)
        task.click_relative = Mock()
        task.back = Mock()
        return task

    def test_switch_account_needs_a_lower_connect_prompt(self):
        for text, top in [('side ui', 950), ('點擊連線', 110), ('点击联线', 110)]:
            with self.subTest(text=text, top=top):
                task = self.switch_screen(text, top)
                self.assertFalse(task.wait_login())
                task.click_relative.assert_not_called()
                self.assertFalse(task.login_screen_visible)
                self.assertFalse(task.logged_in)

    def test_traditional_connect_prompt_after_ocr_simplification(self):
        # The OCR pipeline converts Traditional Chinese before wait_login sees it.
        for prompt in ('點撃連線', '點擊連線', '點擊連接'):
            with self.subTest(prompt=prompt):
                task = self.switch_screen(prompt)
                task.executor.config = {'ocr': {'auto_simplify': True}}
                task.executor.locale = 'zh_TW'
                task.executor.ocr_po_translation = None
                task.executor.text_fix = {}
                BaseWWTask.fix_texts(task, task.frames[0])
                self.assertFalse(task.wait_login())
                self.assertTrue(task.login_screen_visible)
                task.click_relative.assert_called_once()

    def test_simplified_connect_prompt_still_requires_account_icon(self):
        task = self.switch_screen('点击联线')
        task.find_one = lambda *args, **kwargs: None
        self.assertFalse(task.wait_login())
        task.click_relative.assert_not_called()
        self.assertFalse(task.login_screen_visible)

    def test_connect_screen_retries_without_pressing_escape(self):
        for prompt in ('点击连接', '點擊連線', '點擊連接', 'Click to Connect'):
            with self.subTest(prompt=prompt):
                task = self.switch_screen(prompt)
                self.assertFalse(BaseWWTask.is_main(task))
                task.click_relative.assert_called_once_with(0.503, 0.926, hcenter=True, vcenter=True, after_sleep=3)
                task.back.assert_not_called()

    def test_login_timeout_only_queues_exit_for_exit_after_task(self):
        for exit_after in (True, False):
            with self.subTest(exit_after=exit_after):
                executor = Mock()
                executor.current_task.exit_after_task = exit_after
                task = SimpleNamespace(tr=str, info_set=Mock(), executor=executor, logged_in=False)

                def wait_for_world(*args, **kwargs):
                    task.login_screen_visible = True
                    return False

                task.wait_until = Mock(side_effect=wait_for_world)
                with self.assertRaisesRegex(CannotFindException, 'Timed out on the game login screen'):
                    BaseWWTask.ensure_main(task)

                if exit_after:
                    task.executor.submit.assert_called_once_with(communicate.quit.emit, name='quit after login timeout')
                else:
                    task.executor.submit.assert_not_called()


if __name__ == "__main__":
    unittest.main()
