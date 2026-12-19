import unittest
from unittest.mock import Mock, patch

from ok import Box, WaitFailedException
from src.task.FarmEchoTask import FarmEchoTask, RealmRestartError
from src.task.WWOneTimeTask import WWOneTimeTask


class TestFarmEchoRestart(unittest.TestCase):
    def setUp(self):
        task = self.task = object.__new__(FarmEchoTask)
        task.tr = str
        task.send_key = Mock()
        task.click = Mock()
        task.wait_in_team_and_world = Mock()
        task.in_world = lambda: self.screen == 'world'
        task.in_realm = lambda: self.screen in ('realm', 'reconnect')
        task.in_team = lambda: (True, 0, 3)
        task.find_one = lambda name: self.screen in ('prompt', 'other_dialog')
        task.ocr = self.ocr
        task.wait_until = self.wait_until
        self.button = Box(580, 650, 130, 45, name='重新挑战')

    def ocr(self, *args, match):
        text = {'reconnect': '网络异常，正在重新连接中', 'prompt': '重新挑战',
                'other_dialog': '取消'}.get(self.screen, '')
        return [self.button] if match.search(text) else []

    def wait_until(self, condition, **kwargs):
        for _ in range(2):
            self.screen = next(self.frames)
            if state := condition():
                return state

    def test_reconnect_and_delayed_prompt(self):
        self.frames = iter(['reconnect', 'realm', 'reconnect', 'prompt'])
        self.task.restart_in_realm()
        self.task.send_key.assert_called_once()
        self.task.click.assert_called_once_with(self.button, after_sleep=1)
        self.task.wait_in_team_and_world.assert_called_once()

    def test_escape_retried_once_only_after_reconfirming_realm(self):
        self.frames = iter(['realm', 'unknown', 'unknown', 'reconnect', 'realm', 'prompt'])
        self.task.restart_in_realm()
        self.assertEqual(2, self.task.send_key.call_count)
        self.task.click.assert_called_once()

    def test_exhausted_retry_does_not_confirm(self):
        self.frames = iter(['realm'] * 9)
        with self.assertRaises(WaitFailedException):
            self.task.restart_in_realm()
        self.assertEqual(2, self.task.send_key.call_count)
        self.task.click.assert_not_called()

    def test_lost_realm_never_retries_escape(self):
        for screen in ('world', 'reconnect', 'unknown', 'other_dialog'):
            with self.subTest(screen=screen):
                self.frames = iter(['realm'] + [screen] * 5)
                self.task.send_key.reset_mock()
                with self.assertRaises(WaitFailedException):
                    self.task.restart_in_realm()
                self.task.send_key.assert_called_once()
                self.task.click.assert_not_called()

    def test_post_click_timeout_never_repeats_rechallenge(self):
        self.frames = iter(['prompt'])
        self.task.wait_in_team_and_world.side_effect = WaitFailedException()
        with self.assertRaises(RealmRestartError):
            self.task.restart_in_realm()
        self.task.send_key.assert_not_called()
        self.task.click.assert_called_once()

    def test_unknown_dialog_bypasses_generic_retry(self):
        self.task.config = {}
        self.task.info = {}
        self.task.handle_claim_button = Mock()
        self.task.do_run = Mock(side_effect=RealmRestartError())
        with patch.object(WWOneTimeTask, 'run'), self.assertRaises(RealmRestartError):
            self.task.run()
        self.task.handle_claim_button.assert_not_called()
        self.task.do_run.assert_called_once()
