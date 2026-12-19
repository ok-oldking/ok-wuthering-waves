import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from ok.device.interaction_methods.browser import BrowserInteraction
from src.task.DailyTask import DailyTask


class TestDailyActivity(unittest.TestCase):
    def setUp(self):
        self.task = object.__new__(DailyTask)
        self.task.tr = str
        self.task.log_info = Mock()
        self.task.openF2Book = Mock()
        self.task.click = Mock()
        self.task.info_set = Mock()

    def test_daily_completion_accepts_activity_above_reward_threshold(self):
        for score, completed in ((0, False), (99, False), (100, True), (120, True)):
            with self.subTest(score=score):
                self.task.ocr = Mock(side_effect=[
                    [SimpleNamespace(name='40/180')],
                    [SimpleNamespace(name=str(score))],
                ])
                self.assertEqual(self.task.open_daily(), (40, completed))
                self.task.info_set.assert_called_with('total daily points', score)

    def test_activity_reader_rejects_missing_or_ambiguous_values(self):
        for values in ([], ['100', '120'], ['20/100']):
            with self.subTest(values=values):
                self.task.ocr = Mock(return_value=[SimpleNamespace(name=value) for value in values])
                self.assertIsNone(self.task._read_daily_points())


class TestBattlePass(unittest.TestCase):
    def setUp(self):
        self.task = object.__new__(DailyTask)
        self.task.tr = str
        self.task._executor = Mock()
        self.task._executor.method.width = 1920
        self.task._executor.method.height = 1080
        self.task.out_of_ratio = Mock(return_value=False)
        self.task.wait_until = Mock(side_effect=lambda condition, **kwargs: condition())
        for name in ('log_info', 'log_warning', 'sleep', 'ensure_main'):
            setattr(self.task, name, Mock())
        self.task.in_team = Mock(return_value=(False, -1, 1))
        self.task.in_world = Mock(return_value=False)
        self.task.ocr = Mock(return_value=[SimpleNamespace(name='10')])

    def test_browser_world_hud_blocks_reward_clicks_even_with_numbers(self):
        capture = Mock()
        capture.run_in_loop.side_effect = asyncio.run
        capture.page.keyboard = AsyncMock()
        capture.page.mouse = AsyncMock()
        self.task._executor.interaction = BrowserInteraction(capture)
        self.task.in_world.return_value = True
        self.assertFalse(self.task.claim_battle_pass())
        capture.page.keyboard.down.assert_awaited_once_with('Alt')
        capture.page.keyboard.up.assert_awaited_once_with('Alt')
        capture.page.mouse.click.assert_awaited_once()
        self.task.ocr.assert_not_called()
        self.task.log_warning.assert_called_once()
        self.task.ensure_main.assert_called_once()

    def test_pc_rewards_require_page_marker(self):
        interaction = self.task._executor.interaction
        self.task.ocr.return_value = []
        self.assertFalse(self.task.claim_battle_pass())
        self.assertEqual(1, interaction.click.call_count)
        interaction.reset_mock()
        self.task.ocr.return_value = [SimpleNamespace(name='12')]
        self.assertTrue(self.task.claim_battle_pass())
        self.assertEqual(5, interaction.click.call_count)
        interaction.send_key_up.assert_called_once_with('alt')
        self.assertNotIn('post_action', self.task.wait_until.call_args.kwargs)

    def test_click_failure_releases_alt(self):
        interaction = self.task._executor.interaction
        interaction.click.side_effect = RuntimeError('input lost')
        with self.assertRaisesRegex(RuntimeError, 'input lost'):
            self.task.claim_battle_pass()
        interaction.send_key_up.assert_called_once_with('alt')
