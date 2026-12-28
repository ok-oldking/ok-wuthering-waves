import asyncio
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

from ok import Box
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

    def browser(self, entries=('先约电台',), level='58', terminal_stays=False, title='先约电台'):
        self.task._executor.device_manager.get_preferred_device.return_value = {'device': 'browser'}
        capture = Mock()
        capture.run_in_loop.side_effect = asyncio.run
        capture.page.keyboard = AsyncMock()
        capture.page.mouse = AsyncMock()
        # 3.0.35 uses click directly. Newer versions issue move/down/up.
        mouse = capture.page.mouse
        self.clicks = []
        mouse.click.side_effect = lambda x, y, **kw: self.clicks.append((x, y))

        def released(button):
            self.assertEqual(mouse.down.await_count, mouse.up.await_count)
            self.assertEqual(mouse.down.await_args.kwargs['button'], button)
            self.clicks.append(mouse.move.await_args.args)

        mouse.up.side_effect = released
        self.task._executor.interaction = BrowserInteraction(capture)
        self.task.find_one = Mock(side_effect=lambda *_: terminal_stays or not self.clicks)

        def read(x, y, right, bottom, match=None, **kwargs):
            if match is None:
                return []
            if x == 0.40:
                return [Box(1370, 300, 120, 40, name=name) for name in entries if match.search(name)]
            # Browser at 1920x1080. The old level crop only saw the XP fraction.
            markers = [(160, 70, title), (307, 233, level), (542, 210, '200/1000')]
            return [Box(px, py, 1, 1, name=name) for px, py, name in markers
                    if x < px / 1920 < right and y < py / 1080 < bottom and match.search(name)]

        self.task.ocr = Mock(side_effect=read)
        return capture.page

    def test_browser_terminal_entry_and_rewards_without_alt(self):
        page = self.browser()
        self.assertTrue(self.task.claim_battle_pass())
        page.keyboard.press.assert_awaited_once_with('Escape', delay=20)
        page.keyboard.down.assert_not_awaited()
        page.keyboard.up.assert_not_awaited()
        self.assertEqual((1430, 205), self.clicks[0])
        self.assertEqual(5, len(self.clicks))
        # Title and level before claiming, after returning to the tab, and after the final claim.
        self.assertEqual([c.args[0] for c in self.task.ocr.call_args_list if c.kwargs.get('match')],
                         [0.40, 0.048, 0.12, 0.048, 0.12, 0.048, 0.12])
        self.task.ensure_main.assert_called_once()

    def test_browser_world_hud_blocks_reward_clicks_even_with_numbers(self):
        page = self.browser()
        self.task.in_world.return_value = True
        self.assertFalse(self.task.claim_battle_pass())
        self.assertEqual(1, len(self.clicks))
        self.task.ocr.assert_called_once()  # Only the Terminal search
        self.task.log_warning.assert_called_once()
        self.task.ensure_main.assert_called_once()

    def test_missing_or_ambiguous_terminal_entry_skips(self):
        for entries in ((), ('先约电台', '先约电台'), ('先约电台奖励',)):
            page = self.browser(entries)
            self.assertFalse(self.task.claim_battle_pass())
            self.assertFalse(self.clicks)

    def test_browser_checks_terminal_exit_and_level(self):
        for options in (dict(terminal_stays=True), dict(title='终端'), dict(title=''),
                        dict(level='123456789'), dict(level='10/100'), dict(level='')):
            page = self.browser(**options)
            self.assertFalse(self.task.claim_battle_pass())
            self.assertEqual(1, len(self.clicks))

    def test_browser_interruption_never_falls_back_to_alt_or_rewards(self):
        page = self.browser()
        self.task.wait_until.side_effect = InterruptedError
        with self.assertRaises(InterruptedError):
            self.task.claim_battle_pass()
        page.keyboard.down.assert_not_awaited()
        self.assertFalse(self.clicks)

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

    def test_reward_popup_requires_both_exact_buttons_and_reward_heading(self):
        title = Box(920, 255, 80, 40, name='获得')
        unlock = Box(580, 950, 130, 50, name='立即解锁')
        confirm = Box(1240, 950, 70, 50, name='确定')
        for screen in ([], [title, confirm], [unlock, confirm], [title, unlock],
                       [title, unlock, confirm, confirm],
                       [title, unlock, Box(1240, 950, 70, 50, name='确定购买')],
                       [title, unlock, Box(740, 950, 70, 50, name='确定')],
                       [title, Box(1190, 950, 130, 50, name='立即解锁'), confirm],
                       [Box(920, 255, 80, 40, name='解锁确认'), unlock, confirm],
                       [title, unlock, confirm, Box(800, 440, 150, 30, name='消耗星声')]):
            with self.subTest(screen=screen):
                self.task.ocr.return_value = screen
                self.assertIsNone(self.task._battle_pass_reward_button())

    def test_reward_summary_requires_one_continue_prompt(self):
        title = Box(920, 255, 80, 40, name='获得')
        prompt = Box(760, 950, 400, 40, name='点击空白处继续')
        self.task.ocr.return_value = [title, prompt]
        button = self.task._battle_pass_reward_button()
        self.assertIsNotNone(button)
        self.assertEqual(button.name, '点击空白处继续')
        for screen in ([prompt], [title, prompt, prompt],
                       [title, prompt, Box(580, 950, 130, 50, name='立即解锁')],
                       [title, prompt, Box(1240, 950, 70, 50, name='确定')],
                       [title, prompt, Box(800, 440, 150, 30, name='消耗星声')],
                       [title, Box(760, 300, 400, 40, name='点击空白处继续')]):
            with self.subTest(screen=screen):
                self.task.ocr.return_value = screen
                self.assertIsNone(self.task._battle_pass_reward_button())

    def test_delayed_reward_confirmed_once_before_return_to_world(self):
        task = self.task
        task._open_battle_pass = Mock(return_value=True)
        task.click_relative = Mock()
        task.click = Mock()
        confirm = Box(1240, 950, 70, 50, name='确定')
        popup = [Box(920, 255, 80, 40, name='获得'), Box(580, 950, 130, 50, name='立即解锁'), confirm]
        task.ocr.side_effect = [[], [], popup, popup, []]
        task.battle_pass_open = Mock(side_effect=[True, False, True])

        def poll(condition, **kwargs):
            return any(condition() for _ in range(4))

        task.wait_until.side_effect = poll
        self.assertTrue(task.claim_battle_pass())
        task.click.assert_called_once_with(confirm, after_sleep=0.5)
        task.ensure_main.assert_called_once()
        self.assertEqual(task.click_relative.call_count, 4)

    def test_delayed_reward_summary_dismissed_once_before_return_to_world(self):
        task = self.task
        task._open_battle_pass = Mock(return_value=True)
        task.click_relative = Mock()
        task.click = Mock()
        prompt = Box(760, 950, 400, 40, name='点击空白处继续')
        task._battle_pass_reward_button = Mock(side_effect=[prompt, None, None, None])
        task.battle_pass_open = Mock(side_effect=[False, True, True])

        def poll(condition, **kwargs):
            return any(condition() for _ in range(4))

        task.wait_until.side_effect = poll
        self.assertTrue(task.claim_battle_pass())
        task.click.assert_called_once_with(prompt, after_sleep=0.5)
        task.ensure_main.assert_called_once()
        self.assertEqual(task.click_relative.call_count, 4)

    def test_stuck_reward_does_not_repeat_confirmation_or_report_success(self):
        task = self.task
        task._open_battle_pass = Mock(return_value=True)
        task.click_relative = Mock()
        task.click = Mock()
        button = Box(1240, 950, 70, 50, name='确定')
        task._battle_pass_reward_button = Mock(side_effect=[None, button, button, button])
        task.wait_until.side_effect = lambda condition, **kwargs: any(condition() for _ in range(3))
        self.assertFalse(task.claim_battle_pass())
        task.click.assert_called_once_with(button, after_sleep=0.5)
        task.log_warning.assert_called_once()

    def test_unverified_page_blocks_next_claim_and_reports_failure(self):
        task = self.task
        task._open_battle_pass = Mock(return_value=True)
        task.click_relative = Mock()
        task.ocr.return_value = []
        self.assertFalse(task.claim_battle_pass())
        self.assertEqual(task.click_relative.call_count, 3)
        task.log_warning.assert_called_once()
        task.ensure_main.assert_called_once()

    def test_pc_interruption_releases_alt_before_any_click(self):
        interaction = self.task._executor.interaction
        self.task.sleep.side_effect = InterruptedError
        with self.assertRaises(InterruptedError):
            self.task.claim_battle_pass()
        interaction.send_key_up.assert_called_once_with('alt')
        interaction.click.assert_not_called()

    def test_click_failure_releases_alt(self):
        interaction = self.task._executor.interaction
        interaction.click.side_effect = RuntimeError('input lost')
        with self.assertRaisesRegex(RuntimeError, 'input lost'):
            self.task.claim_battle_pass()
        interaction.send_key_up.assert_called_once_with('alt')
