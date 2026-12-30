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
