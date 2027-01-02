import time
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from src.cloud_queue import (
    format_wait,
    format_waiting_message,
    parse_cloud_queue_texts,
    queue_timeout_seconds,
)
from src.task.BaseWWTask import BaseWWTask


class TestCloudQueueParser(unittest.TestCase):
    def test_recognizes_chinese_wait_card(self):
        state = parse_cloud_queue_texts([
            '尊敬的漂泊者', '正在排队中，请稍候', '预计等待时间', '< 90 分钟', '退出排队',
        ])
        self.assertTrue(state.active)
        self.assertEqual(state.wait_seconds, 90 * 60)
        self.assertEqual(state.wait_text, '1 小时 30 分钟')

    def test_recognizes_short_seconds_and_fast_queue(self):
        self.assertEqual(parse_cloud_queue_texts(['预计等待时间', '< 10 秒']).wait_seconds, 10)
        state = parse_cloud_queue_texts(['高速排队中', '预计25分钟'])
        self.assertTrue(state.active)
        self.assertEqual(state.wait_seconds, 25 * 60)

    def test_recognizes_english_and_compound_duration(self):
        state = parse_cloud_queue_texts(['Waiting in queue', 'Estimated wait time', '1 hour 20 minutes'])
        self.assertTrue(state.active)
        self.assertEqual(state.wait_seconds, 80 * 60)

    def test_recognizes_people_ahead(self):
        state = parse_cloud_queue_texts(['前方还有 123 人', '预计等待时间 1 小时 5 分钟'])
        self.assertEqual(state.people_ahead, 123)
        self.assertEqual(state.wait_seconds, 65 * 60)

    def test_accepts_ocr_box_objects_and_fullwidth_symbols(self):
        boxes = [SimpleNamespace(name=n) for n in ['正在排队中', '预计等待时间', '＜ 5 分钟']]
        state = parse_cloud_queue_texts(boxes)
        self.assertEqual(state.wait_seconds, 300)

    def test_recognizes_low_speed_queue_text_from_cloud_screenshot(self):
        # 云鸣潮网页排队实际 OCR 结果："正在低速排队中，请稍候..." / "预计等待时间" / "<18分钟"
        state = parse_cloud_queue_texts([
            '尊敬的漂泊者', '正在低速排队中，请稍候...', '预计等待时间', '<18分钟',
            '快速队列预计最高提速↑95%', '切换', '退出排队',
        ])
        self.assertTrue(state.active)
        self.assertEqual(state.wait_seconds, 18 * 60)
        self.assertEqual(format_waiting_message(state.wait_seconds),
                         '正在等待云游戏进入，预计还有 18 分钟')

    def test_normal_login_text_is_not_queue(self):
        state = parse_cloud_queue_texts(['开始游戏', '登录', '点击连接'])
        self.assertFalse(state.active)
        self.assertIsNone(state.wait_seconds)


class TestCloudQueueBudget(unittest.TestCase):
    def setUp(self):
        from ok import og
        self._old_app = og.my_app
        og.my_app = Mock(logged_in=False)
        self.addCleanup(setattr, og, 'my_app', self._old_app)

    def test_timeout_follows_queue_estimate(self):
        self.assertEqual(queue_timeout_seconds(None, default_timeout=600), 600)
        self.assertEqual(queue_timeout_seconds(10, default_timeout=600), 600)
        budget = queue_timeout_seconds(90 * 60, default_timeout=600)
        self.assertGreaterEqual(budget, 90 * 60)
        self.assertLessEqual(budget, 4 * 3600)
        self.assertEqual(queue_timeout_seconds(10 * 3600, default_timeout=600), 4 * 3600)

    def test_format_wait(self):
        self.assertEqual(format_wait(None), '等待时间识别中')
        self.assertEqual(format_wait(10), '10 秒')
        self.assertEqual(format_wait(300), '5 分钟')
        self.assertEqual(format_wait(3900), '1 小时 5 分钟')

    def test_format_waiting_message(self):
        self.assertEqual(format_waiting_message(None),
                         '正在等待云游戏进入，排队时间识别中…')
        self.assertEqual(format_waiting_message(18 * 60),
                         '正在等待云游戏进入，预计还有 18 分钟')
        self.assertEqual(format_waiting_message(65 * 60, people_ahead=3),
                         '正在等待云游戏进入，预计还有 1 小时 5 分钟（前方 3 人）')

    def make_task(self):
        task = BaseWWTask.__new__(BaseWWTask)
        task._executor = SimpleNamespace(debug=False)
        task.logged_in = False
        task.login_screen_visible = False
        task._update_hwnd = None
        task.is_browser = lambda: True
        task.info_set = Mock()
        task.log_info = Mock()
        task.sleep = Mock()
        task.tr = lambda message: message
        task._reset_cloud_queue_watch()
        return task

    def test_note_queue_extends_deadline(self):
        task = self.make_task()
        state = task._note_cloud_queue(['正在排队中', '预计等待时间', '< 90 分钟'])
        self.assertTrue(state.active)
        self.assertGreater(task._cloud_queue_deadline, time.time() + 90 * 60)
        task.log_info.assert_called_once_with('正在等待云游戏进入，预计还有 1 小时 30 分钟')
        task.info_set.assert_called_once_with('current task', '正在等待云游戏进入，预计还有 1 小时 30 分钟')

    def test_note_queue_ignored_outside_cloud_browser(self):
        task = self.make_task()
        task.is_browser = lambda: False
        state = task._note_cloud_queue(['正在排队中', '预计等待时间', '< 10 分钟'])
        self.assertIsNone(state)
        self.assertEqual(task._cloud_queue_deadline, 0.0)
        task.log_info.assert_not_called()

    def test_queue_log_updates_when_wait_time_appears_and_throttles_same_text(self):
        task = self.make_task()
        task._note_cloud_queue(['正在低速排队中，请稍候...', '预计等待时间'])
        self.assertEqual(task.log_info.call_args_list[-1].args[0],
                         '正在等待云游戏进入，排队时间识别中…')
        task._note_cloud_queue(['正在低速排队中，请稍候...', '预计等待时间', '<18分钟'])
        self.assertEqual(task.log_info.call_args_list[-1].args[0],
                         '正在等待云游戏进入，预计还有 18 分钟')
        calls = task.log_info.call_count
        task._note_cloud_queue(['正在低速排队中，请稍候...', '预计等待时间', '<18分钟'])
        self.assertEqual(task.log_info.call_count, calls)

    def test_wait_login_stays_on_queue_without_clicking(self):
        task = self.make_task()
        task.in_team_and_world = lambda: False
        task.handle_monthly_card = lambda: False
        task.find_one = lambda *args, **kwargs: None
        task.click = Mock(side_effect=AssertionError('must not click start while queued'))
        task.ocr = lambda **kwargs: [
            SimpleNamespace(name='正在排队中，请稍候'),
            SimpleNamespace(name='预计等待时间'),
            SimpleNamespace(name='< 90 分钟'),
        ]
        self.assertFalse(task.wait_login())
        task.click.assert_not_called()
        task.sleep.assert_called_once_with(3)
        self.assertGreater(task._cloud_queue_deadline, time.time() + 90 * 60)

    def test_ensure_main_uses_queue_deadline_after_initial_timeout(self):
        task = self.make_task()
        second = {}
        calls = []

        def fake_wait_until(condition, time_out, **kwargs):
            calls.append(time_out)
            if len(calls) == 1:
                task._note_cloud_queue(['正在排队中', '预计等待时间', '< 90 分钟'])
                return False
            second['timeout'] = time_out
            task.logged_in = True
            return True

        task.wait_until = fake_wait_until
        task.is_main = lambda esc=True: False
        task.ensure_main(esc=False, time_out=1)
        self.assertEqual(len(calls), 2)
        self.assertGreater(second['timeout'], 90 * 60)
        task.sleep.assert_called_with(0.5)

    def test_handle_cloud_disconnect_extends_deadline_for_queue(self):
        task = self.make_task()
        task.find_cloud_disconnect = lambda: [SimpleNamespace(name='退出游戏')]
        task.click = Mock()
        task.wait_login = lambda: False
        calls = []

        def fake_wait_until(condition, time_out, **kwargs):
            calls.append(time_out)
            if len(calls) == 1:
                task._note_cloud_queue(['正在排队中', '预计等待时间', '< 30 分钟'])
                return False
            return True

        task.wait_until = fake_wait_until
        self.assertTrue(task.handle_cloud_disconnect())
        self.assertEqual(len(calls), 2)
        self.assertGreater(calls[1], 30 * 60)


if __name__ == '__main__':
    unittest.main()
