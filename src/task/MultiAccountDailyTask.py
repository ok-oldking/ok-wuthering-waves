import ctypes
import re
from ctypes import wintypes

import win32api
import win32con
import win32gui
import win32process
from pywintypes import error as Win32Error

from ok import Box
from ok.task.exceptions import CaptureException, WaitFailedException
from src.task.DailyTask import DailyTask
from src.task.WWOneTimeTask import WWOneTimeTask
from src.task.BaseCombatTask import BaseCombatTask
from src.task.BaseWWTask import LOGIN_TEXTS
from src.task.MouseResetTask import MouseResetTask
from src.task.task_icons import task_icon

account_pattern = re.compile(r'\*\*\*\*')
login_button_pattern = re.compile(r'(?:登录|登入|登錄|log\s*in|sign\s*in)', re.IGNORECASE)
PER_ACCOUNT_CONFIGURATION = 'Per-account Configuration'
ACCOUNT_CONFIGURATION = 'Account Configuration'

CB_GETCOUNT, CB_GETCURSEL, CB_GETLBTEXT, CB_GETLBTEXTLEN, CB_SETCURSEL = 0x146, 0x147, 0x148, 0x149, 0x14E
CBN_SELCHANGE = 1
_SendMessageW = ctypes.windll.user32.SendMessageW
_SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
_SendMessageW.restype = ctypes.c_ssize_t


def normalize_account_name(account):
    if not account:
        return account
    return account.lower().replace('0', 'o').replace('.con', '.com')


def find_login_combo(game_hwnd):
    """国际服 KRSDK 登录框是原生 #32770 对话框，账号列表是标准 ComboBox。
    后台模式下点击下拉列表项后选择会被撤销（#1316 #1678），所以能找到时直接读写 ComboBox。找不到返回 None。"""
    if not game_hwnd or not win32gui.IsWindow(game_hwnd):
        return None
    _, game_pid = win32process.GetWindowThreadProcessId(game_hwnd)
    combos = []

    def on_child(child, _):
        if (win32gui.GetClassName(child) == 'ComboBox' and win32gui.IsWindowVisible(child)
                and _SendMessageW(child, CB_GETCOUNT, 0, 0) > 0):
            combos.append(child)

    def on_top(hwnd, _):
        if (win32gui.GetClassName(hwnd) == '#32770' and win32gui.IsWindowVisible(hwnd)
                and win32process.GetWindowThreadProcessId(hwnd)[1] == game_pid):
            win32gui.EnumChildWindows(hwnd, on_child, None)

    win32gui.EnumWindows(on_top, None)
    return combos[0] if combos else None


def combo_items(combo):
    items = []
    for i in range(_SendMessageW(combo, CB_GETCOUNT, 0, 0)):
        buf = ctypes.create_unicode_buffer(max(_SendMessageW(combo, CB_GETLBTEXTLEN, i, 0), 0) + 1)
        _SendMessageW(combo, CB_GETLBTEXT, i, ctypes.addressof(buf))
        items.append(buf.value)
    return items


def combo_selected_item(combo):
    index = _SendMessageW(combo, CB_GETCURSEL, 0, 0)
    items = combo_items(combo)
    return items[index] if 0 <= index < len(items) else None


def select_combo_item(combo, index):
    """选中后通知父窗口 CBN_SELCHANGE，和用户手动选择一样让登录框更新当前账号。"""
    _SendMessageW(combo, CB_SETCURSEL, index, 0)
    parent = win32gui.GetParent(combo)
    _SendMessageW(parent, win32con.WM_COMMAND, (CBN_SELCHANGE << 16) | win32gui.GetDlgCtrlID(combo), combo)
    return _SendMessageW(combo, CB_GETCURSEL, 0, 0) == index


class MultiAccountDailyTask(WWOneTimeTask, BaseCombatTask):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "👥 Multi Account Daily Task"
        self.icon = task_icon('multi-account')
        self.group_name = 'Multi-account'
        self.group_icon = task_icon('multi-account')
        self.description = "Automatically switch accounts and run Daily Task for each account"
        self.add_exit_after_config()
        self.default_config[PER_ACCOUNT_CONFIGURATION] = False
        self.config_description.update({
            PER_ACCOUNT_CONFIGURATION: 'Configure tasks separately for each account. When disabled, run the original multi-account daily task.',
            ACCOUNT_CONFIGURATION: 'Edit account order, enabled accounts, tasks and task settings.',
        })
        self.config_type.update({
            PER_ACCOUNT_CONFIGURATION: {'sub_configs': {True: [ACCOUNT_CONFIGURATION]}},
            ACCOUNT_CONFIGURATION: {
                'type': 'button', 'text': 'Configure Accounts', 'callback': self.configure_accounts,
            },
        })
        self.done_set = set()
        self.all_accounts = set()
        self.support_schedule_task = True
        # 当前账号选择交互模式: 'PyDirect' / 'PostMessage' / None（未切换过）
        self._account_selection_interaction = None
        # 保存原始 windows 配置用于恢复
        self._original_windows_config = None

    def _mark_done(self, account):
        normalized = normalize_account_name(account)
        if normalized:
            self.done_set.add(normalized)

    def _is_done(self, account):
        return normalize_account_name(account) in self.done_set

    def _same_account(self, left, right):
        return normalize_account_name(left) == normalize_account_name(right)

    def run(self):
        if self.config.get(PER_ACCOUNT_CONFIGURATION, False):
            # Import lazily: the configured runner inherits the shared login helpers.
            from src.task.MultiAccountConfigTask import MultiAccountConfigTask
            return self.run_task_by_class(MultiAccountConfigTask)
        WWOneTimeTask.run(self)
        self.done_set.clear()
        self.all_accounts.clear()

        self.run_task_by_class(DailyTask)
        self.ensure_main(time_out=100)
        self._switch_to_login()
        detected = self._detect_current_account_from_login()
        self._mark_done(detected)

        self.info_set('Completed', self.done_set)

        while next_account := self._select_and_login_account():
            self.info_set('Completed', self.done_set)
            self.run_task_by_class(DailyTask)
            self._mark_done(next_account)
            self.ensure_main(time_out=100)
            self._switch_to_login()

    def configure_accounts(self):
        # Config button callbacks run on the Qt thread; game work stays in run().
        from PySide6.QtWidgets import QApplication
        from src.gui.MultiAccountConfigDialog import MultiAccountConfigDialog

        dialog = MultiAccountConfigDialog(QApplication.activeWindow(), self)
        try:
            dialog.exec()
        finally:
            dialog.deleteLater()

    def _click_center_offset(self, offset_x, offset_y, after_sleep=0.5):
        h, w = self.frame.shape[:2]
        rel_x = 0.5 + offset_x / w
        rel_y = 0.5 + offset_y / h
        self.click_relative(rel_x, rel_y, after_sleep=after_sleep)

    def _switch_to_login(self):
        self.log_info(self.tr('Switching back to login screen'))
        self.send_key('esc', after_sleep=1.5)
        self.wait_feature('esc_setting')
        self.click_relative(0.04, 0.96, after_sleep=1)
        self.click_confirm(timeout=10)
        self._wait_for_login_screen()
        self.log_info(self.tr('Back at login screen'))

    def _wait_for_login_screen(self):
        # 登录框显示的账号没有 **** 时（非邮箱/手机号账号）OCR 等不到下拉框，原生 ComboBox 也算回到登录界面
        self.wait_until(lambda: self._login_combo() or self.do_find_account_drop_down(),
                        time_out=60, settle_time=2, raise_if_not_found=True)

    def _login_combo(self):
        window = self.hwnd
        if getattr(window, 'is_child_session', False):
            return None
        return find_login_combo(getattr(window, 'hwnd', 0))

    def _select_account_by_combo(self, combo):
        accounts = combo_items(combo)
        for name in accounts:
            self.all_accounts.add(normalize_account_name(name))
        self.info_set('All Accounts', self.all_accounts)
        for index, name in enumerate(accounts):
            if self._is_done(name):
                continue
            if not select_combo_item(combo, index):
                raise Exception(self.tr('Failed to switch account'))
            self.log_info(self.tr('Confirmed selected account: {account}').format(account=name))
            return name
        return None

    def _detect_current_account_from_login(self):
        if combo := self._login_combo():
            if account := combo_selected_item(combo):
                self.log_info(self.tr('Current account: {account}').format(account=account))
                return account
        texts = self.ocr(match=account_pattern)
        if texts:
            self.log_info(self.tr('Current account: {account}').format(account=texts[0]))
            return texts[0].name
        return None

    # ------------------------------------------------------------------
    # 前后台自适应 Interaction 切换
    # ------------------------------------------------------------------

    def _is_game_foreground(self):
        """判断游戏窗口是否在前台"""
        try:
            return self.hwnd.is_foreground()
        except Exception:
            return True  # 保守默认：前台

    def _ensure_account_selection_interaction(self, mode):
        """幂等切换到指定交互模式，不重复调用 update_capture"""
        if self._account_selection_interaction == mode:
            return
        # 从未切换过且目标是 PostMessage：默认就是，跳过以避免 update_capture 副作用
        if mode == 'PostMessage' and self._account_selection_interaction is None:
            self._account_selection_interaction = mode
            return
        if mode == 'PyDirect':
            # 首次切换前保存原始 windows 完整配置
            if self._original_windows_config is None:
                try:
                    self._original_windows_config = dict(
                        self.executor.device_manager.config.get('windows', {}))
                except Exception:
                    self._original_windows_config = {
                        'interaction': 'PostMessage',
                        'capture_method': ['WGC', 'BitBlt_RenderFull'],
                    }
            self.log_info(self.tr('Switching interaction to PyDirect'))
            self.update_capture({
                'windows': {
                    'interaction': 'PyDirect',
                    'capture_method': 'ForegroundBitBlt',
                }
            })
        else:
            # 用保存的原始配置恢复，确保不丢失 top_hwnd_class/exe/hwnd_class 等字段
            config = self._original_windows_config or {
                'interaction': 'PostMessage',
                'capture_method': ['WGC', 'BitBlt_RenderFull'],
            }
            self.log_info(self.tr('Restoring interaction to PostMessage+WGC'))
            self.update_capture({'windows': config})
        self._account_selection_interaction = mode

    def _sync_account_selection_interaction(self):
        """根据游戏前后台状态自动同步交互模式"""
        if getattr(self.hwnd, 'is_child_session', False):
            return
        if self._is_game_foreground():
            self._ensure_account_selection_interaction('PyDirect')
        else:
            self._ensure_account_selection_interaction('PostMessage')

    def _dump_windows(self):
        """诊断：列出当前所有游戏顶层窗口"""
        try:
            window = self.hwnd
            h = getattr(window, 'hwnd', window)
            self.log_info(self.tr('Main hwnd: {hwnd}').format(hwnd=h))
            for i, window_info in enumerate(getattr(window, 'hwnds', ()) or ()):
                try:
                    w, cls_name = self._window_handle_and_class(window_info)
                    self.log_info(self.tr('  Child[{i}]: {h} class={c}').format(
                        i=i, h=w, c=cls_name))
                except (IndexError, TypeError, ValueError) as e:
                    self.log_info(self.tr('  Child[{i}] invalid window info: {e}').format(
                        i=i, e=e))
        except Exception as e:
            self.log_info(self.tr('dump_windows failed: {e}').format(e=e))

    @staticmethod
    def _window_handle_and_class(window_info):
        """Read a window handle and class from supported hwnd info records."""
        if not isinstance(window_info, (tuple, list)):
            raise TypeError('expected a window info tuple')
        if len(window_info) == 2:
            hwnd, class_name = window_info
        else:
            hwnd, class_name = window_info[0], window_info[7]
        if not isinstance(hwnd, int) or hwnd <= 0 or not isinstance(class_name, str):
            raise ValueError('invalid window handle or class')
        return hwnd, class_name

    def _click_foreground_login_window(self):
        """Click a confirmed login label from a fresh foreground capture."""
        window = self.hwnd
        if getattr(window, 'is_child_session', False):
            return False
        main_hwnd = getattr(window, 'hwnd', window)
        if not isinstance(main_hwnd, int) or not main_hwnd or not win32gui.IsWindow(main_hwnd):
            self.log_info('Skipping direct login click: game window is unavailable')
            return False
        try:
            game_pid = win32process.GetWindowThreadProcessId(main_hwnd)[1]
        except Win32Error as e:
            self.log_info(f'Skipping direct login click for game hwnd={main_hwnd}: {e}')
            return False
        windows = {main_hwnd: 'main'}
        for index, window_info in enumerate(getattr(window, 'hwnds', ()) or ()):
            try:
                hwnd, class_name = self._window_handle_and_class(window_info)
                windows.setdefault(hwnd, class_name)
            except (IndexError, TypeError, ValueError) as e:
                self.log_info(f'Skipping invalid window info at index {index}: {e}')

        target = win32gui.GetForegroundWindow()
        if target not in windows:
            self.log_info(f'Skipping direct login click: foreground hwnd={target} is outside the game window list')
            return False
        try:
            if win32process.GetWindowThreadProcessId(target)[1] != game_pid:
                self.log_info(f'Skipping direct login click: hwnd={target} belongs to another process')
                return False
            if target != main_hwnd:
                class_name = win32gui.GetClassName(target)
                if class_name != '#32770' and not class_name.startswith(('CLoginDlg_P_', 'CNativeLoginDlg')):
                    self.log_info(f'Skipping direct login click: hwnd={target} has class {class_name}')
                    return False

            capture = self.executor.method
            if getattr(capture, 'name', None) != 'ForegroundBitBlt':
                return False
            # Use the same origin as ForegroundBitBltCaptureMethod.
            origin = (window.x + window.real_x_offset, window.y + window.real_y_offset)
            try:
                frame = self.executor.next_frame(time_out=1)
            except CaptureException as e:
                self.log_info(f'Skipping direct login click: foreground capture failed for hwnd={target}: {e}')
                return False
            if frame is None:
                return False
            login_area = self.box_of_screen(0.3, 0.3, 0.7, 0.7, hcenter=True, vcenter=True)
            texts = self.find_boxes(self.ocr(frame=frame), boundary=login_area)
            buttons = [box for box in texts if login_button_pattern.fullmatch(box.name.strip())]
            if len(buttons) != 1 or self.find_boxes(texts, match='+86'):
                self.log_info(f'Skipping direct login click: no unique login button confirmed for hwnd={target}')
                return False
            if (self.executor.method is not capture
                    or origin != (window.x + window.real_x_offset, window.y + window.real_y_offset)
                    or win32gui.GetForegroundWindow() != target):
                self.log_info(f'Skipping direct login click: capture or window changed for hwnd={target}')
                return False

            x, y = buttons[0].center()
            point = (origin[0] + x, origin[1] + y)
            hit = win32gui.WindowFromPoint(point)
            if hit != target and not (hit and win32gui.IsChild(target, hit)):
                self.log_info(f'Skipping direct login click: point {point} for hwnd={target} hits hwnd={hit}')
                return False
            win32api.SetCursorPos(point)
            hit = win32gui.WindowFromPoint(point)
            if (win32api.GetCursorPos() != point or win32gui.GetForegroundWindow() != target
                    or (hit != target and not (hit and win32gui.IsChild(target, hit)))):
                self.log_info(f'Skipping direct login click: cursor or window changed for hwnd={target}')
                return False
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTDOWN, 0, 0, 0, 0)
        except Win32Error as e:
            self.log_info(f'Direct login click failed for hwnd={target}: {e}')
            return False
        try:
            self.sleep(0.1)
        finally:
            win32api.mouse_event(win32con.MOUSEEVENTF_LEFTUP, 0, 0, 0, 0)
        self.log_info(f'Sent login click to {windows[target]} hwnd={target} at {point}')
        return True

    def _restore_default_interaction(self):
        """恢复默认 PostMessage+WGC，并清空状态标记"""
        self._ensure_account_selection_interaction('PostMessage')
        self._account_selection_interaction = None

    # ------------------------------------------------------------------
    # 账号选择
    # ------------------------------------------------------------------

    def _click_account_in_list(self):
        accounts = self.ocr(match=account_pattern)
        next_account = None
        for account in accounts:
            self.all_accounts.add(normalize_account_name(account.name))
            self.info_set('All Accounts', self.all_accounts)
            if next_account is None and not self._is_done(account.name):
                next_account = account.name
                self.log_info(self.tr('Click target account: {name} at box ({x},{y}) {w}x{h}').format(
                    name=account.name,
                    x=getattr(account, 'x', 0), y=getattr(account, 'y', 0),
                    w=getattr(account, 'width', 0), h=getattr(account, 'height', 0)))
                self.click(account, down_time=0.1)
                self.sleep(1.5)
        self.log_info(self.tr('Click next account: {account}').format(account=next_account))
        return next_account

    def _select_account_by_keyboard(self):
        """键盘 fallback：用上下箭头 + 回车选择目标账号"""
        accounts = self.ocr(match=account_pattern)
        if not accounts:
            return None

        target_index = None
        target_name = None
        for idx, account in enumerate(accounts):
            name = account.name
            self.all_accounts.add(normalize_account_name(name))
            if target_index is None and not self._is_done(name):
                target_index = idx
                target_name = name

        if target_index is None:
            self.log_info(self.tr('No pending account found for keyboard selection'))
            return None

        self.log_info(self.tr('Keyboard selecting account {name} at index {idx}/{total}').format(
            name=target_name, idx=target_index, total=len(accounts)))

        for i in range(target_index):
            self.send_key('down', after_sleep=0.12)
        self.send_key('enter', after_sleep=1.5)
        return target_name

    def _select_and_login_account(self):
        current_account = None
        mouse_reset_task = self.executor.get_task_by_class(MouseResetTask)
        mouse_reset_was_enabled = mouse_reset_task.enabled if mouse_reset_task else False
        if mouse_reset_was_enabled:
            mouse_reset_task.disable()
        try:
            combo = self._login_combo()
            if combo:
                current_account = self._select_account_by_combo(combo)
                if not current_account:
                    self.log_info(self.tr('No remaining account to run; finishing multi-account daily task'))
                    return None
            # 找不到原生 ComboBox 时（如其他登录界面）走原有的 OCR + 点击流程
            max_retries = 0 if combo else 5
            for attempt in range(1, max_retries + 1):
                # --- 每次重试前根据前后台同步交互模式 ---
                self._sync_account_selection_interaction()

                self.sleep(1)
                drop_down = self.find_account_drop_down()
                if drop_down:
                    self.click(drop_down, after_sleep=2)
                if self.do_find_account_drop_down():
                    self.log_error(self.tr('click drop down no effect'))
                    self.screenshot('multi')
                    continue
                # 点击目标账号，失败则键盘 fallback
                account = self.wait_until(
                    lambda: self._click_account_in_list(),
                    time_out=10, raise_if_not_found=False,
                )
                if not account:
                    if self.all_accounts and all(self._is_done(name) for name in self.all_accounts):
                        self.log_info(self.tr('No remaining account to run; finishing multi-account daily task'))
                        return None
                    account = self._select_account_by_keyboard()
                    if not account:
                        raise WaitFailedException()

                self.sleep(1.5)
                current_account = self._detect_current_account_from_login()
                self.log_info(self.tr('Selected account: {selected}, displayed account: {displayed}').format(
                    selected=account, displayed=current_account))
                if self._same_account(account, current_account):
                    self.log_info(self.tr('Confirmed selected account: {account}').format(account=account))
                    break
                if attempt < max_retries:
                    self.log_info(self.tr('Account display does not match, retrying ({attempt}/{max_retries})').format(
                        attempt=attempt, max_retries=max_retries))
                else:
                    self.log_error(self.tr(
                        'Account selection failed after {max_retries} retries; {account} is still not displayed. Continuing login attempt'
                    ).format(max_retries=max_retries, account=account))
                    raise Exception(self.tr('Failed to switch account'))

            if current_account is None:
                raise WaitFailedException()

            # ensure_main also handles OCR login via the current interaction backend.
            self.sleep(2)
            self._dump_windows()
            if not getattr(self.hwnd, 'is_child_session', False):
                self._click_foreground_login_window()
                self._restore_default_interaction()
            self.logged_in = False

            self.ensure_main(time_out=180)
            self.log_info(self.tr('Login successful'))
            return current_account
        finally:
            # 始终恢复默认 PostMessage+WGC 和 MouseResetTask
            self._restore_default_interaction()
            if mouse_reset_was_enabled:
                mouse_reset_task.enable()

    def find_account_drop_down(self):
        return self.wait_until(self.do_find_account_drop_down, time_out=60, settle_time=2, raise_if_not_found=True)

    def do_find_account_drop_down(self) -> Box | None:
        texts = self.ocr()
        account_boxes = self.find_boxes(texts, account_pattern)
        login_boxes = self.find_boxes(texts, LOGIN_TEXTS)
        if len(account_boxes) == 1 and login_boxes:
            return account_boxes[0]
        return None


from ok import run_task
from config import config

if __name__ == "__main__":
    run_task(config, task=MultiAccountDailyTask, debug=True)
