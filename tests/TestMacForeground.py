import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from ok import Box
from src.combat.CombatCheck import CombatCheck
from src.macos_daily import reward_button, run_daily
from src.macos_entry import disable_triggers, enter_world, game_process, landing
from src.task.CultivationTask import CultivationTask
from src.task.DailyTask import DailyTask
from src.task.TacetTask import TacetTask
from ok.task.exceptions import WaitFailedException


class TestMacForeground(unittest.TestCase):
    def test_existing_instance_is_not_relaunched(self):
        kit = Mock()
        game = object()
        apps = kit.NSRunningApplication.runningApplicationsWithBundleIdentifier_
        apps.return_value = [game]
        self.assertIs(game_process(kit, 'game'), game)
        apps.return_value = [game, game]
        with self.assertRaises(RuntimeError):
            game_process(kit, 'game')
        kit.NSWorkspace.sharedWorkspace.assert_not_called()

    def test_cold_launch_is_bundle_checked(self):
        kit = Mock()
        kit.NSRunningApplication.runningApplicationsWithBundleIdentifier_.return_value = []
        workspace = kit.NSWorkspace.sharedWorkspace()
        launch = workspace.launchApplicationAtURL_options_configuration_error_
        bundle = kit.NSBundle.bundleWithURL_.return_value
        bundle.bundleIdentifier.return_value = 'other'
        with self.assertRaises(RuntimeError):
            game_process(kit, 'game')
        launch.assert_not_called()
        bundle.bundleIdentifier.return_value = 'game'
        app = Mock()
        app.bundleIdentifier.return_value = 'game'
        launch.return_value = app, None
        self.assertIs(game_process(kit, 'game'), app)
        launch.assert_called_once()

    def test_default_triggers_are_turned_off_before_the_concurrency_check(self):
        on, off, onetime = Mock(enabled=True), Mock(enabled=False), Mock(enabled=True)
        disable_triggers(SimpleNamespace(trigger_tasks=[on, off], onetime_tasks=[onetime]))
        on.disable.assert_called_once_with()
        off.disable.assert_not_called()
        onetime.disable.assert_not_called()

    def test_landing_requires_region_and_no_prompt(self):
        task = Mock()
        task.find_one.return_value = task.find_monthly_card.return_value = False
        for tip, region, prompt, expected in [('点击连接', 'Asia', [], True),
                                               ('点击连接', 'Asia', ['确认'], False),
                                               ('登录', 'Asia', [], False),
                                               ('点击连接', '选择服务器', [], False)]:
            task.ocr.side_effect = [[Box(0, 0, 1, 1, name=text)] for text in (tip, region)] + [prompt]
            self.assertEqual(landing(task), expected)
        task.click.assert_not_called()

    @patch('src.macos_entry.check_console')
    @patch('src.macos_entry.landing', return_value=True)
    @patch('src.macos_entry.world', return_value=False)
    def test_timeout_does_not_repeat_entry(self, *mocks):
        task = Mock()
        task.wait_until.side_effect = [True, False]
        with self.assertRaises(RuntimeError):
            enter_world(task)
        task.click.assert_called_once_with(.503, .926)

    def test_lock_region_is_local_to_mac_and_does_not_mutate_template(self):
        box = Box(1434, 959, 30, 29)
        for mac, width, expected in [(False, 1920, 30), (True, 1920, 52), (True, 1600, 30)]:
            task = SimpleNamespace(mac_foreground=mac, width=width, height=1080, get_box_by_name=lambda _: box)
            self.assertEqual(CombatCheck._target_region(task, 'has_target').width, expected)
            self.assertEqual(box.width, 30)

    def test_tacet_suffix_requires_the_right_row_and_button(self):
        task = SimpleNamespace(width=1920, height=1080, DEFEATED_PATTERN=CultivationTask.DEFEATED_PATTERN)
        for suffix in ('', ' I', 'Ⅰ', 'Ⅱ', 'II'):
            name = Box(910, 770, 300, 32, name='荒石高地无音区' + suffix)
            button = Box(1700, 780, 100, 32, name='直接挑战')
            self.assertFalse(CultivationTask.parse_echo_rows(task, [name]))
            rows = CultivationTask.parse_echo_rows(task, [name, button])
            self.assertEqual(bool(rows), suffix not in ('Ⅱ', 'II'))

    def test_claim_requires_f_prompt_after_movement(self):
        task = Mock(mac_foreground=True)
        task.find_f_with_claim_text.side_effect = [False, False]
        with self.assertRaises(WaitFailedException):
            TacetTask.walk_to_tacet_reward(task)
        task.pick_f.assert_not_called()
        task.walk_to_treasure.assert_not_called()

    def test_claim_requires_a_unique_and_affordable_price(self):
        boxes = [Box(x, 660, 30, 30, name=text) for text, x in
                 [('60', 550), ('单倍领取', 680), ('120', 1150), ('双倍领取', 1280)]]
        self.assertEqual(reward_button(boxes, 240, 60), (boxes[1], 60))
        self.assertEqual(reward_button(boxes, 120, 180), (boxes[3], 120))
        for options, current in [(boxes, 59), (boxes + boxes, 240), (boxes[1:], 240)]:
            with self.assertRaises(RuntimeError):
                reward_button(options, current, 180)
        boxes[0].x = 1200
        with self.assertRaises(RuntimeError):
            reward_button(boxes, 240, 180)

    @patch('src.macos_daily.snapshot')
    def test_completed_daily_does_no_work(self, read):
        task = Mock(mac_foreground=True)
        read.return_value = dict(points=140, claimed=[True] * 5, waveplates=63)
        self.assertEqual(DailyTask.run(task)['action'], 'already_complete')
        read.return_value['claimed'][2] = False
        with self.assertRaises(RuntimeError):
            DailyTask.run(task)
        self.assertEqual(task.method_calls, [])

    @patch('src.macos_daily.snapshot')
    def test_unknown_or_insufficient_progress_cannot_farm(self, read):
        task = Mock(config={'Which to Farm': 'Cultivation Target'})
        for used in (None, 0, 181):
            read.return_value = dict(points=0, used=used, waveplates=40, claimed=[False] * 5)
            with self.assertRaises(RuntimeError):
                run_daily(task)
        task.get_task_by_class.assert_not_called()

    @patch('src.macos_daily.read_daily')
    @patch('src.macos_daily.snapshot')
    def test_unfinished_cultivation_spends_only_remaining_amount(self, read, ready):
        task = Mock(config={'Which to Farm': 'Cultivation Target'})
        read.side_effect = [dict(points=80, used=120, waveplates=122, claimed=[False] * 5),
                            dict(points=140, claimed=[True] * 5, waveplates=62)]
        ready.return_value = dict(points=80, used=180, claimed=[False] * 5)
        task.ocr.return_value = [object()]
        farm = task.get_task_by_class.return_value.farm_cultivation
        farm.return_value = 60
        self.assertEqual(run_daily(task)['spent'], 60)
        farm.assert_called_once_with(daily=True, used_stamina=120)
        task.redeem_codes_once.assert_not_called()
        task.run_additional_tasks.assert_not_called()
