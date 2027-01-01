"""Input ownership for do_walk_to_box without a live game."""
import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ok import TaskDisabledException
from src.task.BaseWWTask import BaseWWTask


class Walker(BaseWWTask):
    def __init__(self, **attributes):
        self.__dict__.update(attributes)


class TestWalkInput(unittest.TestCase):
    def setUp(self):
        self.frame, self.stop_at = 0, None
        self.wall = (True,) * 4
        self.goal = ((640, 151),) * 4
        self.events, self.errors = [], {}
        self.on_frame = lambda: None
        self.driver = SimpleNamespace(send_key_up=self.record('up'), mouse_up=self.record('up'))
        self.task = Walker(
            _executor=SimpleNamespace(interaction=self.driver, reset_scene=Mock()), tr=str, log_info=Mock(),
            width_of_screen=lambda x: x * 1280, height_of_screen=lambda y: y * 720,
            wait_until=lambda condition, **_: condition(), next_frame=self.advance,
            find_one=lambda name, threshold: name == 'tool_teleport' or self.wall[self.frame - 1],
            send_key_down=self.record('down'), mouse_down=self.record('down'),
            send_key_up=self.driver.send_key_up, mouse_up=self.driver.mouse_up,
            send_key=self.record('tap'), sleep=Mock(), key_config={'Dodge Key': 'lshift', 'Tool Key': 't'})

    def record(self, action):
        def send(key):
            self.events.append((action, key))
            if (action, key) in self.errors:
                raise self.errors[action, key]
        return send

    def advance(self):
        self.frame += 1
        self.on_frame()
        if self.frame in self.errors:
            raise self.errors[self.frame]

    def walk(self, end=True, hook=False):
        with patch('src.task.BaseWWTask.time') as clock:
            clock.time.side_effect = lambda: self.frame
            return self.task.do_walk_to_box(
                lambda: SimpleNamespace(center=lambda: self.goal[self.frame - 1]),
                time_out=4, end_condition=(lambda: self.stop_at == self.frame) if end else None, use_hook=hook)

    def assert_wall(self, count=1):
        self.assertEqual([('down', 'w')] + [('down', 'right'), ('up', 'right')] * count
                         + [('up', 'w')], self.events)

    def test_arrival(self):
        self.stop_at = 2
        self.assertIs(True, self.walk())
        self.assert_wall()

    def test_timeout(self):
        self.assertIs(False, self.walk())
        self.assert_wall()

    def test_leave_and_reenter(self):
        self.wall = (True, False, False, True)
        self.walk()
        self.assert_wall(2)

    def test_change_direction(self):
        self.goal = ((640, 151),) + ((640, 700),) * 3
        self.walk()
        self.assertEqual([('down', 'w'), ('down', 'right'), ('up', 'right'),
                          ('up', 'w'), ('down', 's'), ('up', 's')], self.events)

    def test_cancel(self):
        self.errors[2] = TaskDisabledException('cancel')
        with self.assertRaisesRegex(TaskDisabledException, 'cancel'):
            self.walk()
        self.assert_wall()

    def test_failed_sprint(self):
        self.errors['down', 'right'] = RuntimeError('button refused')
        with self.assertRaisesRegex(RuntimeError, 'button refused'):
            self.walk()
        self.assertEqual([('down', 'w'), ('down', 'right'), ('up', 'w')], self.events)

    def test_rejected_sprint_is_not_released(self):
        self.task.mouse_down = Mock(return_value=False)
        self.walk()
        self.assert_wall(0)

    def test_cleanup_preserves_capture_error(self):
        self.errors[2] = RuntimeError('capture')
        self.errors['up', 'right'] = TaskDisabledException('already sent')
        with self.assertRaisesRegex(RuntimeError, 'capture'):
            self.walk()
        self.assert_wall()

    def test_mouse_child_does_not_steal_parent_key_up(self):
        driver = self.driver
        driver.hwnd_window = SimpleNamespace(hwnd=7, top_hwnd=0, is_foreground=lambda: False)
        driver.hwnd = 7
        driver.get_key_by_str = lambda key: ord(key.upper())
        driver.make_lparam = Mock(return_value=42)
        driver.post = Mock()
        self.task.mouse_down = lambda key: setattr(driver, 'hwnd', 8)
        win32 = {'win32api': Mock(), 'win32con': SimpleNamespace(WM_KEYUP=0x101),
                 'win32gui': SimpleNamespace(IsWindow=lambda handle: handle in (7, 8))}
        with patch.dict(sys.modules, win32), patch('src.task.BaseWWTask.PostMessageInteraction', type(driver), create=True):
            self.walk()
        driver.post.assert_called_once_with(0x101, ord('W'), 42, hwnd=7)
        self.assertEqual(8, driver.hwnd)
        self.assertEqual([('down', 'w'), ('up', 'right')], self.events)

    def focus_driver(self):
        driver = self.task.executor.interaction
        window = driver.hwnd_window = SimpleNamespace(hwnd=7, top_hwnd=0, active=True, visible_monitors=[])
        window.is_foreground = driver.clickable = lambda: window.active
        held = self.held = set()
        self.repressed = set()
        self.foreground_id = (11, 12)
        self.last_input = 100
        self.pending = []

        def post(check, delay, remove_existing):
            self.assertGreater(delay, 0)
            if remove_existing:
                self.pending[:] = [item for item in self.pending if item != check]
            self.pending.append(check)
            return True

        self.enterContext(patch('src.task.BaseWWTask.og.handler', SimpleNamespace(post=post)))

        def down(key):
            self.record('down')(key)
            held.add(key)
            self.last_input += 1

        def up(key):
            self.assertTrue(window.active)
            self.record('up')(key)
            held.remove(key)
            self.last_input += 1

        def state(vk):
            key = {87: 'w', 2: 'right'}[vk]
            return (0x8000 if key in held else 0) | int(key in self.repressed)

        self.task.send_key_down = self.task.mouse_down = down
        driver.send_key_up = driver.mouse_up = up
        win32 = {'win32api': SimpleNamespace(GetAsyncKeyState=state, GetLastInputInfo=lambda: self.last_input),
                 'win32gui': SimpleNamespace(GetForegroundWindow=lambda: window.hwnd if window.active else 42),
                 'win32process': SimpleNamespace(GetWindowThreadProcessId=lambda _: self.foreground_id)}
        self.enterContext(patch.dict(sys.modules, win32))
        self.enterContext(patch('src.task.BaseWWTask.IS_WINDOWS', True))
        self.enterContext(patch('src.task.BaseWWTask.PynputInteraction', type(driver)))
        self.stop_at = 2
        self.on_frame = lambda: setattr(window, 'active', self.frame == 1)
        return window

    @staticmethod
    def regain(window):
        window.active = True
        for monitor in window.visible_monitors:
            monitor.on_visible(True)

    def test_focus_returns_after_walk(self):
        window = self.focus_driver()
        self.assertTrue(self.walk())
        self.assertEqual([('down', 'w'), ('down', 'right')], self.events)
        self.regain(window)
        self.regain(window)
        self.assert_wall()
        self.assertFalse(self.held)

    def test_focus_returns_after_cancel(self):
        window = self.focus_driver()
        self.errors[2] = TaskDisabledException('cancel')
        with self.assertRaisesRegex(TaskDisabledException, 'cancel'):
            self.walk()
        self.regain(window)
        self.assert_wall()

    def test_wall_release_missed_during_focus_loss(self):
        window = self.focus_driver()
        self.wall = (True, False, False, False)
        self.on_frame = lambda: setattr(window, 'active', self.frame != 2)
        self.stop_at = 3
        self.walk()
        self.assert_wall()

    def test_deferred_release_rejects_changed_window_owner(self):
        window = self.focus_driver()
        self.walk()
        self.foreground_id = (13, 14)
        self.regain(window)
        self.foreground_id = (11, 12)
        self.regain(window)
        self.assert_wall_down_only()

    def test_deferred_release_rejects_changed_device(self):
        window = self.focus_driver()
        self.walk()
        self.task.executor.interaction = Mock()
        self.regain(window)
        self.task.executor.interaction.assert_not_called()
        self.assertEqual([], self.task.executor.interaction.mock_calls)
        self.assert_wall_down_only()

    def test_deferred_release_skips_released_or_new_press(self):
        window = self.focus_driver()
        self.walk()
        self.held.remove('right')
        self.repressed.add('w')
        self.regain(window)
        self.assert_wall_down_only()

    def test_missed_focus_notification_without_next_walk(self):
        window = self.focus_driver()
        self.errors[2] = TaskDisabledException('cancel')
        with self.assertRaisesRegex(TaskDisabledException, 'cancel'):
            self.walk()
        self.assert_wall_down_only()
        window.active = True  # No visibility callback or subsequent walk.
        self.assertEqual(1, len(self.pending))
        self.pending.pop()()
        self.regain(window)
        self.assert_wall()
        self.assertFalse(self.pending)

    def test_new_input_with_consumed_press_bit(self):
        window = self.focus_driver()
        self.walk()
        self.held.remove('w')
        self.held.add('w')  # Another reader already consumed the recent-press bit.
        self.last_input += 1
        self.regain(window)
        self.assert_wall_down_only()

    def test_new_press_between_deferred_sprint_and_direction_release(self):
        window = self.focus_driver()
        self.wall = (True, False, False, False)
        self.stop_at = 3

        def switch():
            if self.frame == 2:
                window.active = False
            if self.frame == 3:
                self.last_input += 2  # W up and down while sprint was pending.
                self.regain(window)

        self.on_frame = switch
        self.walk()
        self.assert_wall_down_only()

    def test_focus_round_trip_before_both_releases(self):
        window = self.focus_driver()

        def switch():
            if self.frame == 2:
                window.active = False
                for monitor in window.visible_monitors:
                    monitor.on_visible(False)
                self.last_input += 2
                self.regain(window)

        self.on_frame = switch
        self.walk()
        self.assert_wall_down_only()
        self.assertFalse(window.visible_monitors)

    def test_clickable_must_not_reclaim_player_input(self):
        window = self.focus_driver()

        def switch():
            if self.frame == 2:
                window.active = False
                self.last_input += 1

        self.on_frame = switch
        self.driver.clickable = lambda: setattr(window, 'active', True) or True
        self.walk()
        self.assert_wall_down_only()

    def test_own_tool_input_before_focus_loss(self):
        window = self.focus_driver()
        self.task.send_key = Mock(side_effect=lambda key: setattr(self, 'last_input', self.last_input + 2))
        self.walk(hook=True)
        self.task.send_key.assert_called_once_with('t')
        self.regain(window)
        self.assert_wall()

    def test_owner_changed_while_checking_focus(self):
        window = self.focus_driver()
        self.walk()

        def switched():
            self.task.executor.current_job = object()
            return True

        self.driver.clickable = switched
        self.regain(window)
        self.assert_wall_down_only()

    def test_deferred_release_needs_input_evidence(self):
        window = self.focus_driver()
        self.walk()
        self.last_input = None
        self.regain(window)
        self.assert_wall_down_only()

    def assert_wall_down_only(self):
        self.assertEqual([('down', 'w'), ('down', 'right')], self.events)
