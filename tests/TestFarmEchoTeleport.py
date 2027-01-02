import unittest
from unittest.mock import Mock, call, patch

from ok import Box
from src.task.FarmEchoTask import FarmEchoTask
from src.task.WWOneTimeTask import WWOneTimeTask


def make_task(config, is_team):
    task = FarmEchoTask.__new__(FarmEchoTask)
    task.config = config
    task.info = {}
    task.total_weekly_number = 12
    task.total_boss_number = 25
    task.nightmare_structure = [5, 10]
    for name in ('ensure_main', 'info_set', 'openF2Book', 'open_boss_book', 'click', 'click_configured_boss_level',
                 'click_team_challenge', 'wait_click_travel', 'wait_in_team_and_world', 'sleep'):
        setattr(task, name, Mock())
    task.book_targets = []
    task.click_on_book_target = lambda serial, total, structure=None, count_from=None: task.book_targets.append(
        (serial, total, structure)) or is_team
    return task


class TestFarmEchoTeleport(unittest.TestCase):

    def make_entry(self, mode, screens):
        task = make_task({'Teleport to Boss': mode}, is_team=False)
        del task.click_on_book_target
        task._find_book_scroll_top = lambda: 0.25
        # Entry fixtures start on row one with no visible scroll thumb.
        task._field_boss_target = Mock(return_value=None)
        task._book_proceed_buttons = lambda: [Mock()]
        task.draw_boxes = Mock()
        task.click_solo_challenge = Mock()
        task.in_team = lambda: (task.screen == 'realm', 0, 3)
        task.in_realm = lambda: task.screen == 'realm'

        def find_one(features, *args, **kwargs):
            if isinstance(features, str):
                return task.screen == 'story'
            if task.screen in ('team', 'map'):
                name = 'team_close' if task.screen == 'team' else 'gray_teleport'
                return Box(0, 0, 10, 10, name=name)

        task.find_one = find_one
        task.next_frame = Mock()
        task.ocr = Mock()
        task.init_parameters = Mock()
        task.tr = str
        task.log_info = Mock()
        task.walk_after_boss_teleport = Mock()

        def wait_until(check, **kwargs):
            while screens:
                task.screen = screens.pop(0)
                result = check()
                if result:
                    return result
            raise TimeoutError()

        task.wait_until = wait_until
        return task

    def test_story_then_loading_directly_into_boss_realm(self):
        task = self.make_entry('Boss Challenge', ['story', 'loading', 'realm'])
        second_read = self.story_boxes()
        task.ocr.side_effect = self.story_boxes() + second_read
        task.teleport_to_configured_boss_and_prepare()
        self.assertIs(task.click.call_args.args[0], second_read[-1][0])
        self.assertTrue(task._in_realm)
        self.assertTrue(task._just_entered_boss_realm)
        self.assertEqual(task._teleport_walk_result, 'realm')
        self.assertEqual(task.click.call_count, 2)
        task.click_team_challenge.assert_not_called()
        task.wait_click_travel.assert_not_called()
        task.walk_after_boss_teleport.assert_not_called()

    @staticmethod
    def story_boxes():
        return [[Box(0, 0, 10, 10, name=text)] for text in
                ('提前到达目标位置可能影响剧情体验，是否确认前往？', '取消', '确认')]

    def test_weekly_story_still_opens_level_selection(self):
        task = self.make_entry('Weekly Challenge', ['story', 'team'])
        task.ocr.side_effect = self.story_boxes() + self.story_boxes()
        self.assertTrue(task.teleport_to_configured_boss())
        task.click_configured_boss_level.assert_called_once()
        task.click_solo_challenge.assert_called_once()
        task.click_team_challenge.assert_called_once()

    def test_ordinary_map_without_story_does_not_confirm(self):
        task = self.make_entry('Boss Challenge', ['map'])
        self.assertFalse(task.teleport_to_configured_boss())
        task.wait_click_travel.assert_called_once()
        task.ocr.assert_not_called()
        self.assertEqual(task.click.call_count, 1)

    def test_direct_realm_without_a_story_prompt(self):
        task = self.make_entry('Boss Challenge', ['loading', 'realm'])
        task.teleport_to_configured_boss_and_prepare()
        self.assertTrue(task._just_entered_boss_realm)
        task.click_team_challenge.assert_not_called()
        task.wait_click_travel.assert_not_called()
        task.ocr.assert_not_called()

    def test_story_with_ambiguous_confirm_is_not_clicked(self):
        task = self.make_entry('Boss Challenge', ['story'])
        boxes = self.story_boxes()
        boxes[-1] *= 2
        task.ocr.side_effect = boxes
        with self.assertRaises(TimeoutError):
            task.teleport_to_configured_boss()
        self.assertEqual(task.click.call_count, 1)

    def test_unrelated_dialog_is_not_clicked(self):
        task = self.make_entry('Boss Challenge', ['story'])
        task.ocr.return_value = [Box(0, 0, 10, 10, name='是否消耗材料？')]
        with self.assertRaises(TimeoutError):
            task.teleport_to_configured_boss()
        self.assertEqual(task.click.call_count, 1)

    def test_changed_story_dialog_is_not_clicked(self):
        task = self.make_entry('Boss Challenge', ['story'])
        task.ocr.side_effect = self.story_boxes() + [[]]
        with self.assertRaises(TimeoutError):
            task.teleport_to_configured_boss()
        self.assertEqual(task.click.call_count, 1)

    def test_special_nightmare_is_found_after_the_nightmare_nests(self):
        task = make_task({'Teleport to Boss': 'Special Nightmare', 'Which Special Nightmare to Teleport': 3},
                         is_team=True)

        self.assertTrue(task.teleport_to_configured_boss())

        task.open_boss_book.assert_called_once_with('mengyan')
        self.assertEqual([(8, 15, [5, 10])], task.book_targets)
        task.click_team_challenge.assert_called_once_with()
        task.click_configured_boss_level.assert_not_called()

    def test_boss_challenge_target_is_unchanged(self):
        task = make_task({'Teleport to Boss': 'Boss Challenge', 'Which Boss Challenge to Teleport': 3},
                         is_team=False)

        self.assertFalse(task.teleport_to_configured_boss())

        task.open_boss_book.assert_called_once_with('qiangdi')
        self.assertEqual([(3, 25, None)], task.book_targets)
        task.wait_click_travel.assert_called_once_with()

    # With too few waveplates (incl. reserve), a "no rewards, enter anyway?" popup shows after
    # solo challenge and before the team screen.
    def test_weekly_challenge_confirms_low_waveplate_popup_before_team_screen(self):
        task = make_task({'Teleport to Boss': 'Weekly Challenge', 'Which Weekly Boss to Teleport': 2},
                         is_team=True)
        task.wait_click_skip_dialog_confirm = Mock()
        steps = Mock()
        for name in ('click_configured_boss_level', 'click', 'wait_click_skip_dialog_confirm', 'click_team_challenge'):
            steps.attach_mock(getattr(task, name), name)

        self.assertTrue(task.teleport_to_configured_boss())

        self.assertEqual([call.click_configured_boss_level(), call.click(0.880, 0.911, after_sleep=2),
                          call.wait_click_skip_dialog_confirm(time_out=1), call.click_team_challenge()],
                         steps.mock_calls)

    def test_reentry_from_f_confirms_low_waveplate_popup_before_starting(self):
        task = make_task({}, is_team=True)
        task.wait_until = Mock(return_value=True)
        task.send_key = Mock()
        task.init_parameters = Mock()
        task.wait_click_skip_dialog_confirm = Mock()
        steps = Mock()
        for name in ('click', 'wait_click_skip_dialog_confirm', 'wait_in_team_and_world'):
            steps.attach_mock(getattr(task, name), name)

        task.enter_configured_boss_realm_from_f()

        self.assertEqual([call.click(0.880, 0.911, after_sleep=2), call.wait_click_skip_dialog_confirm(time_out=1),
                          call.click(0.908, 0.919, after_sleep=5), call.wait_in_team_and_world(time_out=120)],
                         steps.mock_calls)

    def test_popup_mistaken_for_claim_is_retried_at_most_three_times(self):
        task = make_task({}, is_team=True)
        task.do_run = Mock(side_effect=RuntimeError('Teleport to boss failed'))
        task.handle_claim_button = Mock(return_value=True)
        task.handle_monthly_card = Mock(return_value=False)

        with patch.object(WWOneTimeTask, 'run'), self.assertRaises(RuntimeError):
            task.run()

        self.assertEqual(4, task.do_run.call_count)

    def test_farm_continues_after_claim_popup_is_closed(self):
        task = make_task({}, is_team=True)
        task.do_run = Mock(side_effect=[RuntimeError('Teleport to boss failed'), None])
        task.handle_claim_button = Mock(return_value=True)
        task.handle_monthly_card = Mock(return_value=False)

        with patch.object(WWOneTimeTask, 'run'):
            task.run()

        self.assertEqual(2, task.do_run.call_count)

    def test_fenrico_in_realm_skips_open_world_boss_teleport(self):
        task = make_task({'Boss': 'Fenrico'}, is_team=True)
        task._in_realm = True
        task.boss_list = ['Other', 'Fenrico']
        task.in_combat = Mock(return_value=False)
        task.find_f_with_text = Mock(return_value=False)
        task.teleport_to_nearest_boss = Mock()
        task.wait_until = Mock()

        task.manage_boss_interactions()

        task.teleport_to_nearest_boss.assert_not_called()
        task.wait_until.assert_not_called()

    def test_fenrico_in_open_world_teleports_to_nearest_boss(self):
        task = make_task({'Boss': 'Fenrico'}, is_team=False)
        task._in_realm = False
        task.boss_list = ['Other', 'Fenrico']
        task.in_combat = Mock(return_value=False)
        task.find_f_with_text = Mock(return_value=False)
        task.teleport_to_nearest_boss = Mock()
        task.run_until = Mock()
        task.execute_treasure_hunt = Mock()
        task.wait_until = Mock()

        task.manage_boss_interactions()

        task.teleport_to_nearest_boss.assert_called_once_with()
        task.execute_treasure_hunt.assert_called_once_with()
        task.wait_until.assert_called_once_with(task.in_combat, raise_if_not_found=False, time_out=300)


if __name__ == '__main__':
    unittest.main()
