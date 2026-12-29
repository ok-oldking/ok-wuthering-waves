import unittest
from unittest.mock import Mock, patch

import cv2
import numpy as np

from ok import Box
from src.task.MainQuestTask import MainQuestTask


def _make_task():
    task = MainQuestTask.__new__(MainQuestTask)
    task.config = {
        'Skip Dialog': True,
        'Auto Combat': True,
        'Auto Fast Travel': True,
        'Stuck Timeout (s)': 20,
        'Non-World Stuck Timeout (s)': 30,
    }
    task.key_config = {
        'Tool Key': 't',
        'Jump Key': 'space',
        'Resonance Key': 'e',
        'Echo Key': 'q',
        'Liberation Key': 'r',
        'Dodge Key': 'lshift',
    }
    task._executor = Mock()
    task._executor.current_task = task
    task._executor.frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
    task._current_direction = None
    task._current_adjust = None
    task._running_sprint = False
    task._last_objective = ""
    task._last_elevation = None
    task._best_distance = None
    task._last_distance_m = None
    task._last_progress_time = 0.0
    task._last_unstuck_step = 0
    task._last_minimap_patch = None
    task._last_nav_thumb = None
    task._non_world_since = 0.0
    task._non_world_last_change = 0.0
    task._last_non_world_thumb = None
    task._untracked_ticks = 0
    task._teleported_objectives = set()
    task._adjusted_time_objectives = set()
    task._message_objectives_opened = set()
    task._message_idle_since = 0.0
    task._last_ocr_time = 0.0
    task._cached_hud = ("", None, None)
    task._no_marker_since = 0.0
    task._executor.paused = False
    task._paused = False
    task._enabled = True

    task.tr = lambda s: s
    task.log_info = Mock()
    task.log_warning = Mock()
    task.info_set = Mock()
    task.notification = Mock()
    task.pause = Mock()
    task.sleep = Mock()
    task.next_frame = Mock()
    task.send_key = Mock()
    task.send_key_down = Mock()
    task.send_key_up = Mock()
    task.mouse_down = Mock()
    task.mouse_up = Mock()
    task.click = Mock()
    task.click_relative = Mock()
    task.middle_click = Mock()
    task.jump = Mock()
    task.draw_boxes = Mock()
    task.find_one = Mock(return_value=None)
    task.find_feature = Mock(return_value=[])
    task.find_f_with_text = Mock(return_value=None)
    task.find_skip = Mock(return_value=None)
    task.get_task_by_class = Mock(return_value=None)
    task.in_team_and_world = Mock(return_value=True)
    task.in_combat = Mock(return_value=False)
    task.has_target = Mock(return_value=False)
    task.check_health_bar = Mock(return_value=False)
    task.f_break = Mock(return_value=False)
    task.combat_once = Mock()
    task.handle_monthly_card = Mock(return_value=False)
    task.handle_cloud_disconnect = Mock(return_value=False)
    task.wait_login = Mock(return_value=False)
    task.box_of_screen = lambda x, y, to_x, to_y, **kw: Box(
        int(x * 1920), int(y * 1080), int((to_x - x) * 1920), int((to_y - y) * 1080)
    )
    task.width_of_screen = lambda ratio: int(ratio * 1920)
    task.height_of_screen = lambda ratio: int(ratio * 1080)
    task.get_box_by_name = Mock(return_value=Box(36, 28, 186, 185))
    return task


def _draw_gold_quest_marker(frame, cx, cy, outer_r=10, inner_r=4):
    # BGR gold matching HSV (H~25, S~200, V~240)
    cv2.circle(frame, (cx, cy), outer_r, (40, 200, 245), -1)
    cv2.circle(frame, (cx, cy), inner_r, (255, 255, 255), -1)


class TestMainQuestTask(unittest.TestCase):
    def test_recovery_uses_last_observation_after_input_invalidates_capture(self):
        task = _make_task()
        task._quest_frame = task.frame
        task.executor.nullable_frame.return_value = None
        frames = task._notification_images(screenshot=True)
        self.assertEqual(len(frames), 1)
        self.assertIsNot(frames[0], task.frame)
        self.assertTrue(np.array_equal(frames[0], task.frame))
        self.assertEqual(task._notification_images(), [])

    def test_release_keys_independently_and_wait_passively(self):
        task = _make_task()
        task._current_adjust, task._current_direction = 'a', 'w'
        task._running_sprint = True
        task.mouse_up.side_effect = RuntimeError('mouse unavailable')
        task._wait_for_player('stalled', 19)
        task._wait_for_player('marker')
        self.assertEqual([c.args[0] for c in task.send_key_up.call_args_list], ['a', 'w'])
        task.mouse_up.assert_called_once_with(key='right')
        task.pause.assert_not_called()
        task.notification.assert_called_once()


    def test_is_main_quest_tracked_distinguishes_gold_vs_cyan(self):
        task = _make_task()
        blank = np.zeros((1080, 1920, 3), dtype=np.uint8)
        self.assertFalse(task.is_main_quest_tracked(blank))

        cyan_frame = blank.copy()
        cv2.circle(cyan_frame, (32, 285), 12, (240, 210, 60), -1)  # cyan/blue side quest
        self.assertFalse(task.is_main_quest_tracked(cyan_frame))

        gold_frame = blank.copy()
        _draw_gold_quest_marker(gold_frame, 32, 285, outer_r=12, inner_r=4)
        self.assertTrue(task.is_main_quest_tracked(gold_frame))

    def test_find_minimap_quest_marker_ignores_center_arrow_and_finds_ring_marker(self):
        task = _make_task()
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        # Center of minimap Box(36, 28, 186, 185) is (129, 120) -> draw player arrow only
        cv2.circle(frame, (129, 120), 10, (40, 210, 250), -1)
        self.assertIsNone(task.find_minimap_quest_marker(frame))

        # Place gold quest marker in the minimap ring at (105, 65)
        _draw_gold_quest_marker(frame, 105, 65, outer_r=9, inner_r=3)
        marker = task.find_minimap_quest_marker(frame)
        self.assertIsNotNone(marker)
        task._mapless_trial = True
        self.assertIsNone(task.find_minimap_quest_marker(frame))
        mx, my = marker.center()
        self.assertLess(abs(mx - 105), 6)
        self.assertLess(abs(my - 65), 6)

    def test_find_world_quest_marker(self):
        task = _make_task()
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        self.assertIsNone(task.find_world_quest_marker(frame))

        _draw_gold_quest_marker(frame, 960, 420, outer_r=14, inner_r=5)
        marker = task.find_world_quest_marker(frame)
        self.assertIsNotNone(marker)
        mx, my = marker.center()
        self.assertLess(abs(mx - 960), 5)
        self.assertLess(abs(my - 420), 5)

    def test_read_quest_hud_parses_chinese_english_distances_and_elevation(self):
        task = _make_task()
        task.ocr = Mock(return_value=[
            Box(10, 260, 120, 20, name='梦枢心相由心生'),
            Box(10, 290, 100, 20, name='寻找锁瞑'),
            Box(10, 320, 60, 20, name='55米▲'),
        ])
        obj, dist, elev = task.read_quest_hud()
        self.assertEqual(obj, '梦枢心相由心生 | 寻找锁瞑')
        self.assertEqual(dist, 55)
        self.assertEqual(elev, 'up')

        task.ocr = Mock(return_value=[
            Box(10, 260, 120, 20, name='Main Story'),
            Box(10, 290, 100, 20, name='Talk to Rover'),
            Box(10, 320, 60, 20, name='120m▼'),
        ])
        obj, dist, elev = task.read_quest_hud()
        self.assertEqual(obj, 'Main Story | Talk to Rover')
        self.assertEqual(dist, 120)
        self.assertEqual(elev, 'down')

    def test_stuck_detection_escalating_unstuck_then_yield_and_notify(self):
        task = _make_task()
        task._current_direction = 'w'
        task._best_distance = 25
        task._last_progress_time = 100.0
        task.find_minimap_quest_marker = Mock(return_value=None)
        task.find_world_quest_marker = Mock(return_value=None)

        # At 5.5s stalled -> step 1 (jump), no pause yet.
        task._navigate_to_quest_objective(105.5, 25, elevation='up')
        task.jump.assert_called_once()
        task.notification.assert_not_called()
        task.pause.assert_not_called()

        # At 9.5s stalled -> step 2 (back-out + left detour).
        task._navigate_to_quest_objective(109.5, 25, elevation='up')
        task.send_key.assert_any_call('s', down_time=0.8, after_sleep=0.15)
        task.send_key.assert_any_call('a', down_time=0.35, after_sleep=0.15)
        self.assertEqual(task._last_unstuck_step, 2)

        # At 13.5s stalled -> step 3 (back-out + right detour).
        task._navigate_to_quest_objective(113.5, 25, elevation='up')
        task.send_key.assert_any_call('d', down_time=0.4, after_sleep=0.15)
        self.assertEqual(task._last_unstuck_step, 3)

        # At 17.5s stalled with elevation=='up' -> step 4 (wall-run climb).
        task._navigate_to_quest_objective(117.5, 25, elevation='up')
        self.assertEqual(task._last_unstuck_step, 4)

        # At 20.5s stalled -> stop movement, notify with screenshot, and yield to the player.
        task._current_direction = 'w'
        task._navigate_to_quest_objective(120.5, 25, elevation='up')
        task.send_key_up.assert_any_call('w')
        task.notification.assert_called_once()
        _, kwargs = task.notification.call_args
        self.assertTrue(kwargs.get('tray'))
        self.assertTrue(kwargs.get('screenshot'))
        task.pause.assert_not_called()
        self.assertTrue(task.enabled)
        self.assertEqual(task._manual_wait.reason, 'stalled')

    def test_solo_trial_character_detection_and_combat_routing(self):
        task = _make_task()
        task.in_team_and_world = Mock(return_value=False)

        # With world_earth_icon + skill 'e' and no dialog icons -> playable solo trial!
        task.find_one = Mock(side_effect=lambda name, **kw: Box(10, 10, 20, 20) if name in ('world_earth_icon', 'e') else None)
        self.assertTrue(task.is_solo_trial_playable())
        self.assertTrue(task.in_playable_world())

        # If dialogue eye icon is present -> NOT playable world!
        task.find_one = Mock(side_effect=lambda name, **kw: Box(10, 10, 20, 20) if name in ('world_earth_icon', 'e', 'btn_dialog_eye') else None)
        self.assertFalse(task.is_solo_trial_playable())

        # Solo combat routing in step_once()
        task.find_one = Mock(side_effect=lambda name, **kw: Box(10, 10, 20, 20) if name in ('world_earth_icon', 'e') else None)
        task.has_target = Mock(return_value=True)
        task._run_solo_trial_combat = Mock()
        cont = task.step_once()
        self.assertTrue(cont)
        task._run_solo_trial_combat.assert_called_once()

    def test_time_adjust_objective_parsing_and_oneshot_execution(self):
        task = _make_task()
        self.assertIsNone(task._parse_time_adjust_objective('梦枢心相由心生 | 寻找锁瞑'))

        parsed_cn = task._parse_time_adjust_objective('将时间调整至次日08:00')
        self.assertEqual(parsed_cn, {'hour': 8, 'next_day': True})

        parsed_night = task._parse_time_adjust_objective('等待至夜晚再前往广场')
        self.assertEqual(parsed_night, {'hour': 22, 'next_day': False})

        parsed_en = task._parse_time_adjust_objective('Adjust the time to 18:00')
        self.assertEqual(parsed_en, {'hour': 18, 'next_day': False})

        # Verify adjust_in_game_time opens ESC -> clock -> steps -> confirm
        task.in_playable_world = Mock(return_value=True)
        self.assertTrue(task.adjust_in_game_time({'hour': 22, 'next_day': True}))
        task.send_key.assert_any_call('esc', after_sleep=1.2)
        task.click_relative.assert_any_call(0.71, 0.96, after_sleep=1.8)
        task.click_relative.assert_any_call(0.19, 0.14, after_sleep=0.8)
        task.click_relative.assert_any_call(0.52, 0.90, after_sleep=5.0)

        # Verify step_once calls adjust_in_game_time only once per objective text
        task.is_main_quest_tracked = Mock(return_value=True)
        task.read_quest_hud = Mock(return_value=('将时间调整至次日08:00', None, None))
        task.adjust_in_game_time = Mock(return_value=True)
        task._try_interact_f = Mock(return_value=False)
        task._navigate_to_quest_objective = Mock()

        task.step_once()
        task.adjust_in_game_time.assert_called_once_with({'hour': 8, 'next_day': True})

        # Second call with same objective should NOT loop time-adjustment again
        task.adjust_in_game_time.reset_mock()
        task.step_once()
        task.adjust_in_game_time.assert_not_called()

    def test_non_world_static_screen_yields_after_timeout(self):
        task = _make_task()
        task.config['Skip Dialog'] = False
        task.config['Auto Fast Travel'] = False
        task.config['Non-World Stuck Timeout (s)'] = 30
        task._non_world_since = 10.0
        task._non_world_last_change = 10.0
        task._last_non_world_thumb = np.zeros((90, 160), dtype=np.uint8)

        with patch.object(MainQuestTask, 'logged_in', True):
            task._handle_non_world_state(41.0)
        task.notification.assert_called_once()
        task.pause.assert_not_called()
        self.assertEqual(task._manual_wait.reason, 'screen')

    def test_interact_f_skips_far_npc_dialog_but_accepts_close_npc(self):
        task = _make_task()
        f_box = Box(1200, 500, 30, 30)
        task.find_one = Mock(side_effect=lambda name, **kw: f_box if name == 'pick_up_f_hcenter_vcenter' else None)
        task.calculate_color_percentage = Mock(return_value=0.9)
        task.find_feature = Mock(return_value=[Box(1290, 500, 20, 20)])  # dialog_3_dots present

        with patch.object(MainQuestTask, 'f_search_box', Box(1100, 400, 200, 200)):
            # Far from objective (50m) -> ignore random NPC dialog
            self.assertFalse(task._try_interact_f(50))
            task.send_key.assert_not_called()

            # Close to objective (10m) -> press F
            self.assertTrue(task._try_interact_f(10))
            task.send_key.assert_called_once_with('f', after_sleep=0.5)

    def test_step_once_stops_when_no_main_quest_remains(self):
        task = _make_task()
        task.is_main_quest_tracked = Mock(return_value=False)
        task.ensure_main_quest_tracked = Mock(return_value=False)
        task._untracked_ticks = 2

        cont = task.step_once()
        self.assertFalse(cont)
        task.ensure_main_quest_tracked.assert_called_once()
        task.log_info.assert_called()

    def test_step_once_runs_combat_and_resets_stuck(self):
        task = _make_task()
        task.in_combat = Mock(return_value=True)
        task._current_direction = 'w'
        task._best_distance = 40

        cont = task.step_once()
        self.assertTrue(cont)
        task.combat_once.assert_called_once_with(wait_combat_time=1, raise_if_not_found=False)
        self.assertIsNone(task._best_distance)

    def test_handle_dialog_clicks_dialogue_choice_and_advances_eye_dialog(self):
        task = _make_task()
        task.check_skip = Mock(return_value=False)
        choice_top = Box(1300, 450, 20, 20)
        choice_bottom = Box(1300, 550, 20, 20)
        task.find_feature = Mock(side_effect=lambda name, **kw: [choice_bottom, choice_top] if name == 'btn_dialog_3dots' else [])

        self.assertTrue(task._handle_dialog_and_choices())
        task.click.assert_called_once_with(choice_top, after_sleep=0.3)

        # Without choices, if dialog eye icon is visible -> press space to advance.
        task.click.reset_mock()
        task.find_feature = Mock(return_value=[])
        task.find_one = Mock(side_effect=lambda name, **kw: Box(1800, 50, 30, 30) if name == 'btn_dialog_eye' else None)
        self.assertTrue(task._handle_dialog_and_choices())
        task.send_key.assert_called_once_with('space', after_sleep=0.25)

    def test_missing_marker_yields_before_combat_dialog_or_navigation(self):
        task = _make_task()
        task._no_marker_since = 100
        task._last_progress_time = 110
        task._best_distance = 19
        task._navigate_to_quest_objective(114, 19)
        self.assertEqual(task._manual_wait.reason, 'marker')
        task.is_main_quest_tracked = Mock(return_value=True)
        task.read_quest_hud = Mock(return_value=('Explore', 19, None))
        task.in_combat.return_value = True
        for _ in range(5):
            task.step_once()
        task.in_combat.assert_not_called()
        task.send_key.assert_not_called()
        task.send_key_down.assert_not_called()
        task.click.assert_not_called()
        task.notification.assert_called_once()
        task.pause.assert_not_called()

    def test_objective_change_ignores_ocr_punctuation_jitter(self):
        self.assertFalse(MainQuestTask._is_new_objective(
            '梦枢心相由心生·后日谈 | 寻找锁暝',
            '梦枢心相由心生・后日谈 | 寻找锁暝',
        ))
        self.assertTrue(MainQuestTask._is_new_objective(
            '梦枢心相由心生・后日谈 | 前往赴约',
            '梦枢心相由心生・后日谈 | 寻找锁暝',
        ))

    def test_feixun_message_objective_opens_v_and_closes_when_idle(self):
        task = _make_task()
        task.is_main_quest_tracked = Mock(return_value=True)
        task.read_quest_hud = Mock(return_value=('予以明日的花束 | 阅读秧秧发来的飞讯', None, None))
        task._try_interact_f = Mock(return_value=False)
        task._navigate_to_quest_objective = Mock()

        task.step_once()
        task.send_key.assert_called_once_with('v', after_sleep=1.5)

        # Inside Messages UI with no pending message_dialog -> closes after 3s idle.
        task.send_key.reset_mock()
        task.check_skip = Mock(return_value=False)
        task.find_one = Mock(side_effect=lambda name, **kw: Box(10, 10, 40, 40) if name == 'message' else None)
        with patch('src.task.MainQuestTask.time.monotonic', side_effect=[100.0, 103.5]):
            self.assertTrue(task._handle_dialog_and_choices())
            task.send_key.assert_not_called()
            self.assertTrue(task._handle_dialog_and_choices())
            task.send_key.assert_called_once_with('esc', after_sleep=0.8)

    def test_world_marker_not_chased_when_distance_unknown(self):
        task = _make_task()
        task._last_progress_time = 100.0
        task.find_minimap_quest_marker = Mock(return_value=None)
        task.find_world_quest_marker = Mock(return_value=Box(800, 400, 20, 20))
        task._navigate_to_quest_objective(101.0, distance_m=None)
        task.find_world_quest_marker.assert_not_called()

    def test_multi_waypoint_distance_jump_resets_baseline(self):
        task = _make_task()
        task._best_distance = 14
        task._last_distance_m = 14
        task._last_progress_time = 100.0
        progressed = task._update_navigation_progress(110.0, distance_m=78)
        self.assertTrue(progressed)
        self.assertEqual(task._best_distance, 78)
        self.assertEqual(task._last_progress_time, 110.0)

    def test_follow_objective_uses_scene_motion_as_progress(self):
        task = _make_task()
        task._last_objective = '跟随白猫前进'
        task._best_distance = 20
        task._last_distance_m = 22
        task._last_progress_time = 100.0
        task._nav_scene_moving = Mock(return_value=True)
        progressed = task._update_navigation_progress(110.0, distance_m=24)
        self.assertTrue(progressed)
        self.assertEqual(task._last_progress_time, 110.0)

    def test_post_cutscene_return_resets_stuck_tracking(self):
        task = _make_task()
        task._non_world_since = 90.0
        task._best_distance = 3
        task._last_progress_time = 90.0
        task.is_main_quest_tracked = Mock(return_value=True)
        task.read_quest_hud = Mock(return_value=('跟随白猫前进', 25, None))
        task._try_interact_f = Mock(return_value=False)
        task._navigate_to_quest_objective = Mock()

        task.step_once()
        self.assertEqual(task._non_world_since, 0.0)
        self.assertIsNone(task._best_distance)

    def test_story_domain_skips_quest_log_retracking(self):
        task = _make_task()
        task.is_main_quest_tracked = Mock(return_value=False)
        task.find_one = Mock(side_effect=lambda name, **kw: Box(10, 10, 20, 20) if name == 'illusive_realm_exit' else None)
        task.ensure_main_quest_tracked = Mock()
        task.read_quest_hud = Mock(return_value=('深入战场', 32, None))
        task._try_interact_f = Mock(return_value=False)
        task._navigate_to_quest_objective = Mock()
        task._untracked_ticks = 5

        task.step_once()
        task.ensure_main_quest_tracked.assert_not_called()

    def test_find_minimap_quest_marker_detects_domain_gold_question_circle(self):
        task = _make_task()
        frame = np.zeros((1080, 1920, 3), dtype=np.uint8)
        # Solid gold '?' circle in minimap ring (no white star pixels)
        cv2.circle(frame, (165, 95), 9, (40, 200, 245), -1)
        marker = task.find_minimap_quest_marker(frame)
        self.assertIsNotNone(marker)
        mx, my = marker.center()
        self.assertLess(abs(mx - 165), 6)
        self.assertLess(abs(my - 95), 6)


if __name__ == '__main__':
    unittest.main()
