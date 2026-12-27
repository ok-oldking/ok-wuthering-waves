"""云鸣潮（浏览器云游戏）异常自动重启：模块行为 + 刷 4C 的开关与接入点。

云游戏挂机时画面卡死、连续识别超时、断线错误页这些异常，页面里的会话已经坏了，
reload 救不回来，只能关掉浏览器重开。这里验证恢复链只在这些前提下介入：
  0. 默认关闭（``Cloud Error Restarts`` = 0），用户自己选次数才会重启；
  1. 本地客户端出错不重启、不重试，异常原样抛出；程序错误也不重启；
  2. 云游戏出错 → 重启 → 重跑，重跑成功即返回；
  3. 同一个错误连续 3 次（或超过次数上限）就停，不会无限重启；
  4. 重启浏览器不可用时回退刷新页面；wait_ready=False 不去等进入大世界；
  5. 刷 4C 只在「云游戏 + Teleport to Boss 不是 No + 次数大于 0」时接入恢复链，
     弹窗重试只重跑 farm_once，不再回到 run（否则两层重启次数相乘）。
"""

import unittest
from unittest.mock import Mock, patch

from ok import CannotFindException, TaskDisabledException, WaitFailedException
from src import cloud_restart
from src.cloud_restart import run_with_cloud_restart
from src.task.FarmEchoTask import FarmEchoTask, RealmRestartError, _cloud_auto_restart_enabled
from src.task.WWOneTimeTask import WWOneTimeTask


def cloud_freeze(message='cloud game page frozen, wait image timed out'):
    """云串流/识别超时那类"页面坏了"的错误。"""
    return WaitFailedException(message)


def make_cloud_task(**overrides):
    task = Mock()
    task.name = 'Farm 4C'
    task.config = {'Cloud Error Restarts': '5'}
    task.is_browser = Mock(return_value=True)
    task.executor.current_task = task
    task.executor.exit_event.is_set.return_value = False
    task.log_error = Mock()
    task.log_warning = Mock()
    task.log_info = Mock()
    task.info_set = Mock()
    task.sleep = Mock()
    task.next_frame = Mock()
    task.ensure_main = Mock()
    task.logged_in = True
    for key, value in overrides.items():
        setattr(task, key, value)
    return task


class TestRunWithCloudRestart(unittest.TestCase):

    def test_local_client_is_not_retried(self):
        task = make_cloud_task(is_browser=Mock(return_value=False))
        runner = Mock(side_effect=cloud_freeze())
        with patch.object(cloud_restart, 'restart_and_wait') as restart:
            with self.assertRaises(WaitFailedException):
                run_with_cloud_restart(task, runner)
        restart.assert_not_called()
        self.assertEqual(1, runner.call_count)

    def test_cloud_error_restarts_then_resumes(self):
        task = make_cloud_task()
        runner = Mock(side_effect=[cloud_freeze(), 'done'])
        with patch.object(cloud_restart, 'restart_and_wait', return_value=True) as restart:
            self.assertEqual('done', run_with_cloud_restart(task, runner))
        restart.assert_called_once()
        self.assertEqual(2, runner.call_count)
        task.log_error.assert_called_once()

    def test_same_error_three_times_gives_up(self):
        task = make_cloud_task()
        runner = Mock(side_effect=cloud_freeze())
        with patch.object(cloud_restart, 'restart_and_wait', return_value=True) as restart:
            with self.assertRaises(WaitFailedException):
                run_with_cloud_restart(task, runner)
        self.assertEqual(3, runner.call_count)
        self.assertEqual(2, restart.call_count)

    def test_stops_after_max_restarts(self):
        task = make_cloud_task()
        runner = Mock(side_effect=[cloud_freeze(f'frozen {i}') for i in range(10)])
        with patch.object(cloud_restart, 'restart_and_wait', return_value=True) as restart:
            with self.assertRaises(WaitFailedException):
                run_with_cloud_restart(task, runner, max_restarts=2)
        self.assertEqual(3, runner.call_count)
        self.assertEqual(2, restart.call_count)

    def test_config_can_disable_restarts(self):
        task = make_cloud_task()
        task.config = {'Cloud Error Restarts': '0'}
        runner = Mock(side_effect=cloud_freeze())
        with patch.object(cloud_restart, 'restart_and_wait') as restart:
            with self.assertRaises(WaitFailedException):
                run_with_cloud_restart(task, runner)
        restart.assert_not_called()
        self.assertEqual(1, runner.call_count)

    def test_default_config_is_off(self):
        # 没有配置项 = 0 次，与改动前的行为一致
        task = make_cloud_task(config={})
        runner = Mock(side_effect=cloud_freeze())
        with patch.object(cloud_restart, 'restart_and_wait') as restart:
            with self.assertRaises(WaitFailedException):
                run_with_cloud_restart(task, runner)
        restart.assert_not_called()
        self.assertEqual(1, runner.call_count)

    def test_legacy_alias_is_not_read(self):
        # 只认真正定义出来的配置项，undefined 的别名不再生效
        task = make_cloud_task(config={'CloudAutoRestartCount': '5'})
        runner = Mock(side_effect=cloud_freeze())
        with patch.object(cloud_restart, 'restart_and_wait') as restart:
            with self.assertRaises(WaitFailedException):
                run_with_cloud_restart(task, runner)
        restart.assert_not_called()

    def test_programming_error_is_not_retried(self):
        task = make_cloud_task()
        runner = Mock(side_effect=KeyError('Echo Count'))
        with patch.object(cloud_restart, 'restart_and_wait') as restart:
            with self.assertRaises(KeyError):
                run_with_cloud_restart(task, runner)
        restart.assert_not_called()
        self.assertEqual(1, runner.call_count)

    def test_unknown_error_without_cloud_hint_is_not_retried(self):
        task = make_cloud_task()
        runner = Mock(side_effect=RuntimeError('boom'))
        with patch.object(cloud_restart, 'restart_and_wait') as restart:
            with self.assertRaises(RuntimeError):
                run_with_cloud_restart(task, runner)
        restart.assert_not_called()

    def test_disconnect_and_timeout_are_retried(self):
        for error in (TimeoutError('timed out'), ConnectionError('connection reset by peer'),
                      RuntimeError('cloud game disconnected, please reconnect')):
            task = make_cloud_task()
            runner = Mock(side_effect=[error, 'done'])
            with self.subTest(error=repr(error)), \
                    patch.object(cloud_restart, 'restart_and_wait', return_value=True) as restart:
                self.assertEqual('done', run_with_cloud_restart(task, runner))
            restart.assert_called_once()

    def test_task_disabled_is_never_retried(self):
        task = make_cloud_task()
        runner = Mock(side_effect=TaskDisabledException())
        with patch.object(cloud_restart, 'restart_and_wait') as restart:
            with self.assertRaises(TaskDisabledException):
                run_with_cloud_restart(task, runner)
        restart.assert_not_called()

    def test_stop_event_aborts_before_running(self):
        task = make_cloud_task()
        task.executor.exit_event.is_set.return_value = True
        runner = Mock()
        with self.assertRaises(TaskDisabledException):
            run_with_cloud_restart(task, runner)
        runner.assert_not_called()


class TestRestartableCauses(unittest.TestCase):
    """根因判断：任务层包装过的异常、以及明确不许重启的异常。"""

    def test_wrapped_timeout_is_restartable(self):
        """传送阶段统一抛 RuntimeError('Teleport to boss failed') from e。

        真正的卡死原因是里面的 WaitFailedException，只看最外层会把"画面卡死"判成
        "重启没用"，重启后续刷正好卡在传送这一步就再也救不回来。
        """
        error = RuntimeError('Teleport to boss failed')
        error.__cause__ = WaitFailedException('wait image timed out')
        self.assertTrue(cloud_restart.is_restartable(error))

    def test_wrapped_programming_error_is_not_restartable(self):
        error = RuntimeError('Teleport to boss failed')
        error.__cause__ = KeyError('Echo Count')
        self.assertFalse(cloud_restart.is_restartable(error))

    def test_realm_restart_error_opts_out(self):
        """未确认的重新挑战不能靠重开浏览器"继续"，它要停下来等人看。"""
        self.assertFalse(cloud_restart.is_restartable(RealmRestartError('boss not found')))
        self.assertTrue(cloud_restart.restart_opted_out(RealmRestartError('boss not found')))

    def test_cannot_find_is_not_restartable(self):
        """"这一帧没找到目标"多半是加载瞬间或模板不符，重启浏览器代价大且一样找不到。"""
        self.assertFalse(cloud_restart.is_restartable(CannotFindException("can't find dialog right button")))

    def test_error_chain_is_cycle_safe(self):
        error = RuntimeError('boom')
        error.__cause__ = error
        self.assertFalse(cloud_restart.is_restartable(error))
        self.assertEqual(1, len(cloud_restart._error_chain(error)))

    def test_wrapped_teleport_failure_restarts_in_the_loop(self):
        error = RuntimeError('Teleport to boss failed')
        error.__cause__ = WaitFailedException('cloud game page frozen, wait image timed out')
        task = make_cloud_task()
        runner = Mock(side_effect=[error, 'done'])
        with patch.object(cloud_restart, 'restart_and_wait', return_value=True) as restart:
            self.assertEqual('done', run_with_cloud_restart(task, runner))
        restart.assert_called_once()

    def test_realm_restart_error_stops_the_loop(self):
        task = make_cloud_task()
        runner = Mock(side_effect=RealmRestartError('Rechallenge did not finish loading. Stopped.'))
        with patch.object(cloud_restart, 'restart_and_wait') as restart:
            with self.assertRaises(RealmRestartError):
                run_with_cloud_restart(task, runner)
        restart.assert_not_called()
        self.assertEqual(1, runner.call_count)


class TestRestartLimit(unittest.TestCase):

    def test_reads_the_task_option(self):
        for value, expected in (('0', 0), ('1', 1), ('3', 3), ('5', 5), ('999', 5), (3, 3),
                                ('garbage', cloud_restart.DEFAULT_MAX_RESTARTS)):
            task = Mock(config={'Cloud Error Restarts': value})
            with self.subTest(value=value):
                self.assertEqual(expected, cloud_restart.restart_limit(task))

    def test_defaults_to_zero_when_unset(self):
        self.assertEqual(0, cloud_restart.restart_limit(Mock(config={})))
        self.assertEqual(0, cloud_restart.restart_limit(Mock(config=None)))

    def test_override_wins(self):
        task = Mock(config={'Cloud Error Restarts': '0'})
        self.assertEqual(2, cloud_restart.restart_limit(task, 2))


class TestRestartAndWait(unittest.TestCase):

    def test_falls_back_to_reload_when_browser_restart_fails(self):
        task = make_cloud_task()
        with patch.object(cloud_restart, 'restart_browser', return_value=False), \
                patch.object(cloud_restart, 'reload_page', return_value=True) as reload_page:
            self.assertTrue(cloud_restart.restart_and_wait(task))
        reload_page.assert_called_once_with(task)
        task.sleep.assert_called_once_with(cloud_restart.PAGE_SETTLE_SECONDS)
        task.ensure_main.assert_called_once()
        self.assertFalse(task.logged_in)

    def test_browser_restart_skips_reload(self):
        task = make_cloud_task()
        with patch.object(cloud_restart, 'restart_browser', return_value=True), \
                patch.object(cloud_restart, 'reload_page') as reload_page:
            self.assertTrue(cloud_restart.restart_and_wait(task))
        reload_page.assert_not_called()

    def test_wait_ready_false_does_not_wait_for_world(self):
        task = make_cloud_task()
        with patch.object(cloud_restart, 'restart_browser', return_value=True), \
                patch.object(cloud_restart, 'reload_page'):
            cloud_restart.restart_and_wait(task, wait_ready=False)
        task.ensure_main.assert_not_called()


class TestRestartBrowser(unittest.TestCase):

    def test_framework_rebinds_browser_only_for_active_task(self):
        task = make_cloud_task()
        manager = task.executor.device_manager
        browser = type('BrowserCaptureMethod', (), {'close': Mock(), 'connected': lambda self: True})
        old = manager.capture_method = browser()
        manager.do_start.side_effect = lambda notify: setattr(manager, 'capture_method', browser())
        task.executor.current_task = object()
        self.assertFalse(cloud_restart.restart_browser(task))
        task.executor.current_task = task
        task.enabled = False
        self.assertFalse(cloud_restart.restart_browser(task))
        old.close.assert_not_called()
        task.enabled = True
        self.assertTrue(cloud_restart.restart_browser(task))
        old.close.assert_called_once()
        manager.do_start.assert_called_once_with(notify=False)
        self.assertIsNot(old, manager.capture_method)

    def test_no_device_manager_returns_false(self):
        task = make_cloud_task(executor=None)
        self.assertFalse(cloud_restart.restart_browser(task))

    def test_non_browser_capture_is_ignored_by_reload(self):
        capture = Mock(spec=['do_get_frame'])
        task = make_cloud_task()
        task.executor.device_manager.capture_method = capture
        self.assertFalse(cloud_restart.reload_page(task))


class FarmEchoFixture(unittest.TestCase):

    def make_task(self, config):
        task = object.__new__(FarmEchoTask)
        task.config = {'Cloud Error Restarts': '3', **config}
        task.info = {}
        task.name = 'Farm 4C'
        task.log_info = Mock()
        return task


class TestFarmEchoCloudSwitch(FarmEchoFixture):

    def test_disabled_when_teleport_is_no(self):
        task = self.make_task({'Teleport to Boss': 'No'})
        task.is_browser = lambda: True
        self.assertFalse(_cloud_auto_restart_enabled(task))

    def test_disabled_by_default(self):
        # 用户没把「Cloud Error Restarts」调大时不重启浏览器
        task = self.make_task({'Teleport to Boss': 'Boss Challenge'})
        task.config['Cloud Error Restarts'] = '0'
        task.is_browser = lambda: True
        self.assertFalse(_cloud_auto_restart_enabled(task))

    def test_enabled_when_teleport_cloud_and_restarts_allowed(self):
        for value in ('Weekly Challenge', 'Boss Challenge', 'Special Nightmare'):
            task = self.make_task({'Teleport to Boss': value})
            task.is_browser = lambda: True
            self.assertTrue(_cloud_auto_restart_enabled(task), value)

    def test_disabled_on_local_client(self):
        task = self.make_task({'Teleport to Boss': 'Boss Challenge'})
        task.is_browser = lambda: False
        self.assertFalse(_cloud_auto_restart_enabled(task))

    def test_disabled_when_detection_raises(self):
        task = self.make_task({'Teleport to Boss': 'Boss Challenge'})

        def boom():
            raise RuntimeError('device not ready')

        task.is_browser = boom
        self.assertFalse(_cloud_auto_restart_enabled(task))

    def test_cloud_run_wraps_farm_once(self):
        task = self.make_task({'Teleport to Boss': 'Boss Challenge'})
        task.is_browser = lambda: True
        task.farm_once = Mock(return_value='done')
        seen = {}

        def fake_restart(task_arg, runner, **kwargs):
            seen['task'] = task_arg
            seen['runner'] = runner
            return runner()

        with patch('src.cloud_restart.run_with_cloud_restart', fake_restart):
            self.assertEqual('done', task.run(2))
        self.assertIs(task, seen['task'])
        task.farm_once.assert_called_once_with(2)

    def test_local_run_skips_recovery(self):
        task = self.make_task({'Teleport to Boss': 'Boss Challenge'})
        task.is_browser = lambda: False
        task.farm_once = Mock(return_value='done')
        with patch('src.cloud_restart.run_with_cloud_restart') as recovery:
            self.assertEqual('done', task.run())
        recovery.assert_not_called()
        task.farm_once.assert_called_once_with(3)


class TestFarmOnceRetry(FarmEchoFixture):

    def test_popup_retry_does_not_reenter_run(self):
        task = self.make_task({'Teleport to Boss': 'Boss Challenge'})
        task.do_run = Mock(side_effect=[RuntimeError('boom'), 'ok'])
        task.handle_claim_button = Mock(return_value=True)
        task.handle_monthly_card = Mock(return_value=False)
        task.handle_cloud_disconnect = Mock(return_value=False)
        task.run = Mock(side_effect=AssertionError('must not re-enter run'))

        with patch.object(WWOneTimeTask, 'run', lambda self: None):
            self.assertEqual('ok', task.farm_once(1))
        self.assertEqual(2, task.do_run.call_count)
        task.run.assert_not_called()


if __name__ == '__main__':
    unittest.main()
