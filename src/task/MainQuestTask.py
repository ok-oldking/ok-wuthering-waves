import difflib
import re
import time

import cv2
import numpy as np

from ok import Box, Logger
from src.task.AutoCombatTask import AutoCombatTask
from src.task.AutoPickTask import AutoPickTask
from src.task.BaseCombatTask import BaseCombatTask, CharDeadException
from src.task.BaseWWTask import calculate_angle_clockwise, convert_bw, f_white_color
from src.task.FastTravelTask import FastTravelTask
from src.task.SkipBaseTask import SkipBaseTask
from src.task.SkipDialogTask import AutoDialogTask
from src.task.WWOneTimeTask import WWOneTimeTask
from src.task.quest_corridor import corridor_offset, corridor_progress, walk_corridor
from src.task.quest_targets import approach_checklist, checklist_recovery, has_checklist
from src.task.quest_targets import checklist_progress, select_checklist_target
from src.task.quest_documents import close_train_schedule
from src.task.quest_diary import close_story_diary
from src.task.quest_dialogue import letterbox_choice_skip
from src.task.quest_bright_skip import bright_story_skip
from src.task.quest_enemy import marked_enemy
from src.task.quest_exploration import labeled_exploration_marker
from src.task.quest_clearance import EscortSteering
from src.task.quest_stars import checklist_star
from src.task.quest_obstacle import steer_past_obstacle
from src.task.quest_follow import FOLLOW_OBJECTIVE_RE, follow_marker
from src.task.quest_story import player_idle
from src.task.quest_form import SoloFormCombat
from src.task.quest_trial import has_mapless_quest_hud
from src.task.quest_hud import parse_quest_hud
from src.task.quest_minimap import inside_minimap
from src.task.quest_navigation import is_new_waypoint
from src.task.quest_playback import observe_playback
from src.task.task_icons import task_icon

logger = Logger.get_logger(__name__)

# Gold main-story icon HSV bounds (minimap marker, 3D marker, left quest tracker).
GOLD_HSV_LOWER = np.array([18, 90, 170], dtype=np.uint8)
GOLD_HSV_UPPER = np.array([36, 255, 255], dtype=np.uint8)
MINIMAP_GOLD_HSV_LOWER = np.array([18, 95, 175], dtype=np.uint8)
MINIMAP_GOLD_HSV_UPPER = np.array([36, 255, 255], dtype=np.uint8)
WHITE_STAR_HSV_LOWER = np.array([0, 0, 225], dtype=np.uint8)
WHITE_STAR_HSV_UPPER = np.array([180, 65, 255], dtype=np.uint8)

MAIN_QUEST_HEADER_RE = re.compile(r'潮汐任务|潮汐任務|Main\s*Quest', re.IGNORECASE)
TRACK_BUTTON_RE = re.compile(r'^(追踪|追蹤|Track)$', re.IGNORECASE)
PROCEED_BUTTON_RE = re.compile(r'^(前往|快速旅行|Proceed|Navigate|Fast\s*Travel)$', re.IGNORECASE)
CANCEL_TRACK_RE = re.compile(r'^(取消追踪|取消追蹤|Untrack|Cancel\s*Track)$', re.IGNORECASE)
GO_TO_AREA_RE = re.compile(r'请前往|請前往|前往.*(?:城|区|域|岛|谷|山|境)|Go\s+to\b', re.IGNORECASE)
TIME_ADJUST_RE = re.compile(
    r'(?:将|將)?时间调(?:整)?|调(?:整)?时间|等待至|等到(?:次日|明天|白天|夜晚|晚上|早晨|清晨|黄昏|傍晚|午夜|\d{1,2}[:：]\d{2})|'
    r'Adjust\s+(?:the\s+)?(?:in-?game\s+)?time|Wait\s+until\b',
    re.IGNORECASE,
)
TIME_HOUR_RE = re.compile(r'(\d{1,2})\s*[:：]\s*(\d{2})')
TIME_NEXT_DAY_RE = re.compile(r'次日|明天|翌[日晨]|next\s+day|tomorrow', re.IGNORECASE)
TIME_NIGHT_RE = re.compile(r'夜|晚|午夜|night|midnight|evening', re.IGNORECASE)
TIME_MORNING_RE = re.compile(r'早|晨|白天|上午|morning|daytime|dawn', re.IGNORECASE)
TIME_NOON_RE = re.compile(r'中午|正午|午间|noon|afternoon', re.IGNORECASE)
TIME_DUSK_RE = re.compile(r'黄昏|傍晚|dusk|sunset', re.IGNORECASE)
MESSAGE_OBJECTIVE_RE = re.compile(
    r'飞讯|飛訊|查看(?:短)?消息|阅读.*(?:消息|讯息)|Check\s+Message|Read.*Message',
    re.IGNORECASE,
)

DEFAULT_INTERACT_BLACKLIST = ['开始合成', '领取奖励', 'Claim', '合成台', '开始烹饪', 'Synthesis', 'Cooking', '旁听']

QUEST_TAB_X = 0.039
QUEST_TAB_MAIN_Y = 0.303
QUEST_ACTION_BTN_X = 0.87
QUEST_ACTION_BTN_Y = 0.915
MAP_PROCEED_BTN_X = 0.91
MAP_PROCEED_BTN_Y = 0.93


class MainQuestTask(SoloFormCombat, WWOneTimeTask, SkipBaseTask, BaseCombatTask):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = "🧭 Auto Main Quest"
        self.icon = task_icon('map')
        self.description = (
            "Automatically progress through Main Story Quests (dialogue, combat, travel, and interaction). "
            "Waits for manual help when stuck and resumes automatically."
        )
        self.default_config = {
            'Skip Dialog': True,
            'Auto Combat': True,
            'Auto Fast Travel': True,
            'Stuck Timeout (s)': 20,
            'Non-World Stuck Timeout (s)': 30,
        }
        self.config_description = {
            'Skip Dialog': 'Automatically skip or advance quest dialogue, choices, and messages.',
            'Auto Combat': 'Automatically fight enemies encountered during main story quests.',
            'Auto Fast Travel': 'Automatically fast travel to nearby beacons when the objective is far away.',
            'Stuck Timeout (s)': 'Seconds without navigation progress before requesting help.',
            'Non-World Stuck Timeout (s)': 'Seconds without progress outside the open world before requesting help.',
        }
        self._current_direction = None
        self._current_adjust = None
        self._running_sprint = False
        self._last_objective = ""
        self._last_elevation = None  # 'up', 'down', or None
        self._best_distance = None
        self._last_distance_m = None
        self._last_progress_time = 0.0
        self._last_unstuck_step = 0
        self._corridor_step = None
        self._last_minimap_patch = None
        self._last_nav_thumb = None
        self._non_world_since = 0.0
        self._non_world_last_change = 0.0
        self._last_non_world_thumb = None
        self._untracked_ticks = 0
        self._teleported_objectives = set()
        self._adjusted_time_objectives = set()
        self._message_objectives_opened = set()
        self._message_idle_since = 0.0
        self._last_ocr_time = 0.0
        self._cached_hud = ("", None, None)
        self._no_marker_since = 0.0
        self._manual_wait = None

    def _reset_stuck_tracking(self, now=None):
        now = time.monotonic() if now is None else now
        self._best_distance = None
        self._last_distance_m = None
        self._last_progress_time = now
        self._follow_track = EscortSteering()
        self._playback = None
        self._diary_action = None
        self._last_unstuck_step = 0
        self._corridor_step = None
        self._last_minimap_patch = None
        self._last_nav_thumb = None
        self._non_world_since = 0.0
        self._non_world_last_change = now
        self._last_non_world_thumb = None
        self._no_marker_since = 0.0

    def _stop_all_movement(self):
        if self._running_sprint or self._current_direction:
            try:
                self.mouse_up(key='right')
            except Exception as exc:
                self.log_warning(f'Could not release sprint: {exc}')
        self._running_sprint = False
        for key in (self._current_adjust, self._current_direction):
            if key:
                try:
                    self.send_key_up(key)
                except Exception as exc:
                    self.log_warning(f'Could not release {key}: {exc}')
        self._current_adjust = self._current_direction = None

    _corridor_entry = None

    def find_skip(self):
        return super().find_skip() or bright_story_skip(self)

    def _story_skip(self):
        return super()._story_skip() or letterbox_choice_skip(self)

    def _wait_for_player(self, reason, distance=None):
        if self._manual_wait is None:
            self._corridor_entry = corridor_offset(self, self._last_objective, getattr(self, '_quest_frame', None))
        super()._wait_for_player(reason, distance)

    def _recovery_sample(self, wait):
        sample = super()._recovery_sample(wait) or corridor_progress(self, wait, self._corridor_entry)
        if not sample and has_checklist(wait.objective):
            sample = checklist_recovery(self, wait)
        if sample or not (wait.reason == 'stalled' and wait.distance is not None
                          and FOLLOW_OBJECTIVE_RE.search(wait.objective or '')):
            return sample
        # A companion can set off again after reaching the player.
        if not self.in_playable_world() or not self.is_main_quest_tracked():
            return None
        objective, distance, elevation = self.read_quest_hud()
        star = follow_marker(self.frame)
        if (objective != wait.objective or distance is None or not star
                or self.find_one('revive_confirm_hcenter_vcenter', threshold=.8)):
            return None
        departed = wait.distance <= 4 and distance >= wait.distance + 3
        # A rejected lateral route can be replaced by a verified forward route.
        # Require the in-world label to agree with the tracker, not just a star.
        if not departed and self._follow_track.rejected in ('a', 'd'):
            x, y = star.center()
            if abs(x - self.width_of_screen(.5)) < self.width_of_screen(.13) and y < self.height_of_screen(.48):
                label = star.copy(x_offset=-star.width, y_offset=star.height,
                                  width_offset=2 * star.width, height_offset=star.height * .25)
                departed = any(re.fullmatch(rf'{distance}\s*(米|m)', b.name.strip(), re.I)
                               for b in self.ocr(box=label, log=False) or [])
        if departed:
            return objective, distance, elevation, False, tuple(v // 40 for v in star.center())

    def run(self):
        if self._manual_wait is None:
            WWOneTimeTask.run(self)
        self._teleported_objectives.clear()
        self._adjusted_time_objectives.clear()
        self._message_objectives_opened.clear()
        self._message_idle_since = 0.0
        self._last_objective = self._manual_wait.objective if self._manual_wait else ""
        self._last_elevation = None
        self._cached_hud = ("", None, None)
        self._last_ocr_time = 0.0
        self._untracked_ticks = 0
        previous_track = getattr(self, '_follow_track', None)
        self._reset_stuck_tracking()
        if self._manual_wait and previous_track:
            self._follow_track = previous_track
        self.info_set('Status', self.tr('Waiting for player') if self._manual_wait else 'Running')
        self.info_set('Objective', self._last_objective)
        self.info_set('Distance', '')

        try:
            while True:
                if not self.step_once():
                    break
        finally:
            self._manual_wait = None
            self._quest_frame = None
            self._stop_all_movement()

    def in_playable_world(self):
        """Return True in normal party HUD or a solo trial-character playable segment."""
        if self.in_team_and_world():
            return True
        return self.is_solo_trial_playable()

    def is_solo_trial_playable(self):
        """Detect a 1-character solo story segment where party slots (1/2/3) are absent.

        Exclude dialogue before checking the normal or reduced quest HUD.
        """
        if self.find_one('btn_dialog_eye', threshold=0.75) or self.find_one('btn_auto_play_dialog', threshold=0.75):
            return False
        if self.find_skip():
            return False
        has_world_or_domain_icon = bool(
            self.find_one('world_earth_icon', threshold=0.55, frame_processor=convert_bw)
            or self.find_one('illusive_realm_exit', threshold=0.7, frame_processor=convert_bw)
        )
        if not has_world_or_domain_icon:
            self._mapless_trial = has_mapless_quest_hud(self)
            if (not self._mapless_trial and self.config.get('Auto Combat', True)
                    and sum(bool(self.find_one(key, threshold=.7)) for key in ('t', 'e', 'r', 'q')) >= 3):
                self._mapless_trial = bool(self.check_health_bar())
            return self._mapless_trial
        has_skill_or_quest = bool(
            self.find_one('e', threshold=0.7)
            or self.find_one('t', threshold=0.7)
            or self.find_one('q', threshold=0.7)
            or self.find_one('r', threshold=0.7)
            or self.is_main_quest_tracked()
        )
        return has_skill_or_quest

    def _in_solo_combat(self, passive=False):
        if super()._in_solo_combat(passive=passive):
            return True
        return marked_enemy(self, self._cached_hud)

    def step_once(self):
        """Execute one tick of the main quest state machine.

        Returns True to continue looping, or False when all main quests are complete.
        """
        self.next_frame()
        self._quest_frame = self.frame
        self._mapless_trial = False
        now = time.monotonic()

        if self._manual_wait is not None:
            if observe_playback(self, now) or close_story_diary(self):
                return True
            self._observe_player(now)
            return True

        in_party = self.in_team_and_world()
        solo_playable = False if in_party else self.is_solo_trial_playable()

        if not in_party and not solo_playable:
            self._stop_all_movement()
            self._handle_non_world_state(now)
            return True

        # Back in playable world: if returning from a cutscene/dialog/loading screen, reset stuck timers & best_distance.
        if self._non_world_since != 0.0:
            self._reset_stuck_tracking(now)
        self._non_world_since = 0.0
        self._last_non_world_thumb = None

        # 1. Combat takes priority (full party or solo trial character).
        if self.config.get('Auto Combat', True):
            if in_party and self.in_combat():
                self._stop_all_movement()
                self._run_quest_combat()
                self._reset_stuck_tracking()
                return True
            if solo_playable and self._in_solo_combat():
                self._stop_all_movement()
                self._run_solo_trial_combat()
                self._reset_stuck_tracking()
                return True

        # 2. Check if main story quest (gold icon) is tracked on HUD (skip inside story domains).
        in_story_domain = bool(self.find_one('illusive_realm_exit', threshold=0.7, frame_processor=convert_bw))
        if not in_story_domain and not self.is_main_quest_tracked():
            self._untracked_ticks += 1
            if self._untracked_ticks >= 3:
                self._stop_all_movement()
                self._untracked_ticks = 0
                has_quest = self.ensure_main_quest_tracked()
                if not has_quest:
                    self.info_set('Status', 'Completed')
                    self.log_info(self.tr('No active Main Story Quest found. Stopping task.'), notify=True)
                    return False
                self._reset_stuck_tracking()
                return True
        else:
            self._untracked_ticks = 0

        # 3. Read quest objective, distance & elevation periodically (every ~0.8s).
        objective_text, distance_m, elevation = self._read_quest_hud_cached(now)
        self._labeled_marker = None
        if objective_text and distance_m is None:
            self._labeled_marker, distance_m = labeled_exploration_marker(self, objective_text)
        self._last_elevation = elevation
        if objective_text and self._is_new_objective(objective_text, self._last_objective):
            self._last_objective = objective_text
            self.info_set('Objective', objective_text)
            self.log_info(f'Main quest objective: {objective_text}')
            self._reset_stuck_tracking(now)

        if distance_m is not None:
            elev_suffix = ' ▲' if elevation == 'up' else (' ▼' if elevation == 'down' else '')
            self.info_set('Distance', f'{distance_m}m{elev_suffix}')

        # 4. Handle "Adjust the in-game time" objectives automatically (once per objective).
        time_target = self._parse_time_adjust_objective(objective_text)
        if time_target is not None and objective_text not in self._adjusted_time_objectives:
            self._adjusted_time_objectives.add(objective_text)
            self._stop_all_movement()
            if self.adjust_in_game_time(time_target):
                self._reset_stuck_tracking()
                return True

        # 4b. Handle "Read Feixun / Message" objectives (press V to open Messages).
        if objective_text and MESSAGE_OBJECTIVE_RE.search(objective_text):
            msg_key = self._normalize_objective_text(objective_text)
            if msg_key not in self._message_objectives_opened:
                self._message_objectives_opened.add(msg_key)
                self._stop_all_movement()
                self.info_set('Status', 'Opening Messages (V)')
                self.log_info(f'Opening Feixun/Messages for objective: {objective_text}')
                self.send_key('v', after_sleep=1.5)
                self._reset_stuck_tracking()
                return True

        # 5. Check for interaction (F prompt).
        if (self._labeled_marker is None or distance_m <= 5) and self._try_interact_f(distance_m):
            self._reset_stuck_tracking()
            return True

        # 6. If objective is in another region or very far, try quest Fast Travel once per objective.
        if self.config.get('Auto Fast Travel', True):
            need_travel = (
                (objective_text and GO_TO_AREA_RE.search(objective_text) and distance_m is None)
                or (distance_m is not None and distance_m > 250)
            )
            travel_key = objective_text or f'dist_{distance_m}'
            if need_travel and travel_key not in self._teleported_objectives:
                self._teleported_objectives.add(travel_key)
                self._stop_all_movement()
                if self.try_quest_fast_travel():
                    self._reset_stuck_tracking()
                    return True

        # 7. Navigate toward the gold quest marker and monitor for getting stuck.
        self._navigate_to_quest_objective(now, distance_m, elevation)
        return True

    def _run_quest_combat(self):
        self.info_set('Status', 'Combat')
        self.log_info('Entering main quest combat')
        try:
            self.combat_once(wait_combat_time=1, raise_if_not_found=False)
        except CharDeadException:
            self._wait_for_player('combat')

    def _parse_time_adjust_objective(self, objective_text):
        """Parse a time-adjustment objective into a target dict, or None if not a time objective."""
        if not objective_text or not TIME_ADJUST_RE.search(objective_text):
            return None
        next_day = bool(TIME_NEXT_DAY_RE.search(objective_text))
        hour = None
        m = TIME_HOUR_RE.search(objective_text)
        if m:
            parsed_hour = int(m.group(1))
            if 0 <= parsed_hour <= 23:
                hour = parsed_hour
        if hour is None:
            if TIME_NIGHT_RE.search(objective_text):
                hour = 22
            elif TIME_DUSK_RE.search(objective_text):
                hour = 18
            elif TIME_NOON_RE.search(objective_text):
                hour = 12
            elif TIME_MORNING_RE.search(objective_text):
                hour = 8
            else:
                hour = 8
        return {'hour': hour, 'next_day': next_day}

    def adjust_in_game_time(self, target):
        """Open the ESC clock UI and advance in-game time toward target{'hour', 'next_day'}."""
        hour = target.get('hour', 8)
        next_day = target.get('next_day', False)
        self.info_set('Status', f'Adjusting time ({hour:02d}:00)')
        self.log_info(f'Adjusting in-game time to ~{hour:02d}:00 (next_day={next_day})')

        self.send_key('esc', after_sleep=1.2)
        self.next_frame()
        # Clock icon in the ESC menu bottom bar (same coordinates as BaseWWTask.change_time_to_night).
        self.click_relative(0.71, 0.96, after_sleep=1.8)
        self.next_frame()

        # Select next-day tab when requested, or default time preset.
        if next_day:
            self.click_relative(0.19, 0.14, after_sleep=0.8)

        # Click the +2h / step-forward arrow (0.82, 0.53) to advance the clock.
        if hour >= 20 or hour < 5:
            clicks = 4
        elif hour >= 16:
            clicks = 3
        elif hour >= 11:
            clicks = 2
        else:
            clicks = 1
        for _ in range(clicks):
            self.click_relative(0.82, 0.53, after_sleep=0.6)

        # Confirm time change button at bottom center.
        self.click_relative(0.52, 0.90, after_sleep=5.0)
        for _ in range(2):
            if self.in_playable_world():
                break
            self.send_key('esc', after_sleep=0.8)
            self.next_frame()
        return True

    def _handle_non_world_state(self, now):
        if self._non_world_since == 0.0:
            self._non_world_since = now
            self._non_world_last_change = now

        # Check login / monthly card / cloud disconnect.
        if not self.logged_in and self.wait_login():
            self._non_world_last_change = now
            return
        if self.handle_monthly_card():
            self._non_world_last_change = now
            return
        if self.handle_cloud_disconnect():
            self._non_world_last_change = now
            return

        # Revive dialog.
        if revive := self.find_one('revive_confirm_hcenter_vcenter', threshold=0.8):
            self.click(revive, after_sleep=1.5)
            self._non_world_last_change = now
            self.info_set('Status', 'Reviving')
            return

        # Reward / claim popup.
        if self.find_one('claim_cancel_button_hcenter_vcenter', horizontal_variance=0.05,
                         vertical_variance=0.1, threshold=0.8):
            self.send_key('esc', after_sleep=0.5)
            self._non_world_last_change = now
            self.info_set('Status', 'Closing reward popup')
            return

        # Map / Fast travel button (reuse FastTravelTask / BaseWWTask logic).
        if self.config.get('Auto Fast Travel', True):
            if self._try_fast_travel_on_map():
                self._non_world_last_change = now
                self.info_set('Status', 'Fast traveling')
                return

        # Dialog / Cutscene / Messages / Choices (reuse SkipBaseTask & AutoDialogTask).
        if observe_playback(self, now) or close_story_diary(self):
            return
        if self.config.get('Skip Dialog', True):
            if self._handle_dialog_and_choices():
                self._non_world_last_change = now
                self.info_set('Status', 'Advancing dialog')
                return

        # Measure visual screen change to distinguish animated cutscenes/loading from static stuck screens.
        if self._screen_changed_significantly():
            self._non_world_last_change = now
            self.info_set('Status', 'Cutscene / Loading')
            self.sleep(0.3)
            return

        non_world_timeout = float(self.config.get('Non-World Stuck Timeout (s)', 30))
        elapsed = now - self._non_world_last_change
        if elapsed >= non_world_timeout:
            self._wait_for_player('screen')
            return

        self.sleep(0.3)

    def _try_fast_travel_on_map(self):
        if self.click_skip_dialog_confirm():
            return True
        if self.find_one('gray_teleport', threshold=0.75):
            fast_travel = self.get_task_by_class(FastTravelTask)
            if fast_travel:
                results = self.ocr(box=self.box_of_screen(0.7, 0.89, 1, 1), match=fast_travel.match)
                if results:
                    self.click_traval_button()
                    self.sleep(1.0)
                    return True
            else:
                self.click_traval_button()
                self.sleep(1.0)
                return True
        return False

    def _handle_dialog_and_choices(self):
        # 1. Skip button & skip confirmation (from SkipBaseTask).
        if self.check_skip():
            return True

        # 2. Message / Feixun chat overlay (reuse AutoDialogTask.skip_message logic).
        if self.find_one('message', horizontal_variance=0.15):
            if msg_box := self.find_one('message_dialog', vertical_variance=0.4, horizontal_variance=0.2):
                self._message_idle_since = 0.0
                auto_dialog = self.get_task_by_class(AutoDialogTask)
                if auto_dialog is not None:
                    auto_dialog.skip_message()
                else:
                    click = msg_box.copy(y_offset=2.5 * msg_box.height)
                    click.width = self.width_of_screen(0.63)
                    self.click(click, after_sleep=0.2)
                return True
            # No pending reply box visible: wait briefly for incoming messages, then close Messages.
            now = time.monotonic()
            if self._message_idle_since == 0.0:
                self._message_idle_since = now
            elif now - self._message_idle_since >= 3.0:
                self._message_idle_since = 0.0
                self.log_info('Messages conversation finished; closing Messages (ESC)')
                self.send_key('esc', after_sleep=0.8)
            return True
        self._message_idle_since = 0.0

        # 3. Dialogue choices on the right side of the screen.
        choice_box = self.box_of_screen(0.55, 0.35, 0.96, 0.88)
        for choice_feature in ('btn_dialog_3dots', 'btn_dialog_arrow', 'dialog_3_dots'):
            choices = self.find_feature(choice_feature, box=choice_box, threshold=0.72)
            if choices:
                top_choice = min(choices, key=lambda b: b.y)
                self.log_info(f'Clicking dialogue choice: {choice_feature}')
                self.click(top_choice, after_sleep=0.3)
                return True

        # 4. Close button on story/tutorial overlay.
        if close_train_schedule(self):
            return True
        if close_btn := self.find_one('btn_dialog_close', threshold=0.8):
            self.click(close_btn, after_sleep=0.3)
            return True

        # 5. Active dialogue without Skip (eye or auto-play icon visible): advance with Space.
        if (self.find_one('btn_dialog_eye', threshold=0.75)
                or self.find_one('btn_auto_play_dialog', threshold=0.75)):
            self.send_key('space', after_sleep=0.25)
            return True

        return False

    def _screen_changed_significantly(self, threshold=3.5):
        frame = self.frame
        if frame is None:
            return False
        small = cv2.resize(frame, (160, 90), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        if self._last_non_world_thumb is None:
            self._last_non_world_thumb = gray
            return True
        diff = float(np.mean(cv2.absdiff(gray, self._last_non_world_thumb)))
        self._last_non_world_thumb = gray
        return diff >= threshold

    def is_main_quest_tracked(self, frame=None):
        """Return True if the left quest tracker currently shows the gold Main Quest icon."""
        frame = self.frame if frame is None else frame
        if frame is None:
            return False
        h, w = frame.shape[:2]
        icon_crop = frame[int(h * 0.24):int(h * 0.295), int(w * 0.005):int(w * 0.035)]
        if icon_crop.size == 0:
            return False
        hsv = cv2.cvtColor(icon_crop, cv2.COLOR_BGR2HSV)
        gold_mask = cv2.inRange(hsv, GOLD_HSV_LOWER, GOLD_HSV_UPPER)
        min_pixels = max(25, int(icon_crop.shape[0] * icon_crop.shape[1] * 0.03))
        return int(np.count_nonzero(gold_mask)) >= min_pixels

    def read_quest_hud(self):
        """Read tracked quest title, objective text, distance (m), and elevation ('up'/'down'/None)."""
        boxes = self.ocr(box=self.box_of_screen(0.005, 0.24, 0.21, 0.365), log=False)
        hud, self._checklist_target = select_checklist_target(self, boxes, parse_quest_hud(boxes))
        return hud

    @staticmethod
    def _normalize_objective_text(text):
        """Strip punctuation/whitespace so minor OCR jitter does not look like a new objective."""
        return re.sub(r'[^0-9A-Za-z\u4e00-\u9fff]+', '', text or '').lower()

    @classmethod
    def _is_new_objective(cls, current_text, previous_text):
        """Return True only when the normalized objective text genuinely changed."""
        count = checklist_progress(current_text)
        if count and checklist_progress(previous_text) and count != checklist_progress(previous_text):
            return True
        cur = cls._normalize_objective_text(current_text)
        if not cur:
            return False
        prev = cls._normalize_objective_text(previous_text)
        if not prev:
            return True
        if cur == prev or cur in prev or prev in cur:
            return False
        return difflib.SequenceMatcher(None, cur, prev).ratio() < 0.72

    def _read_quest_hud_cached(self, now, interval=0.8):
        if FOLLOW_OBJECTIVE_RE.search(self._last_objective or '') or has_checklist(self._last_objective):
            interval = min(interval, .24)
        if now - self._last_ocr_time >= interval or not self._cached_hud[0]:
            self._cached_hud = self.read_quest_hud()
            self._last_ocr_time = now
        return self._cached_hud

    def ensure_main_quest_tracked(self):
        """Open the Quest Log (J), select the Main Quest tab, and track/proceed the active main quest.

        Returns True if a main quest was found and tracked, False if no main quest is available.
        """
        self.info_set('Status', 'Tracking Main Quest')
        self.log_info('Opening Quest Log to track Main Story Quest')
        self.send_key('j', after_sleep=1.2)
        self.next_frame()

        # Click the Main Quest tab (2nd icon on the left bar).
        self.click_relative(QUEST_TAB_X, QUEST_TAB_MAIN_Y, after_sleep=0.8)
        self.next_frame()

        # Verify we are on the Main Quest tab and inspect bottom-right buttons.
        header = self.ocr(box=self.box_of_screen(0.02, 0.02, 0.25, 0.12), match=MAIN_QUEST_HEADER_RE, log=False)
        if not header:
            self.log_warning('Could not confirm Main Quest tab header; returning to world')
            self.send_key('esc', after_sleep=0.8)
            return True

        btn_boxes = self.ocr(box=self.box_of_screen(0.58, 0.85, 0.99, 0.98), log=False)
        track_btn = self.find_boxes(btn_boxes, match=TRACK_BUTTON_RE)
        proceed_btn = self.find_boxes(btn_boxes, match=PROCEED_BUTTON_RE)
        cancel_btn = self.find_boxes(btn_boxes, match=CANCEL_TRACK_RE)

        if not track_btn and not proceed_btn and not cancel_btn:
            # No active main quest buttons visible -> all main quests done.
            self.send_key('esc', after_sleep=0.8)
            return False

        if track_btn:
            self.log_info('Clicking Track on Main Story Quest')
            self.click(track_btn[0], after_sleep=1.2)
            self.next_frame()
        elif cancel_btn:
            # Main quest is already tracked; just close the Quest Log back to the world.
            self.log_info('Main Story Quest is already tracked; closing Quest Log')
            self.send_key('esc', after_sleep=0.8)
            return True
        elif proceed_btn and self.config.get('Auto Fast Travel', True):
            self.log_info('Clicking Proceed on Main Story Quest')
            self.click(proceed_btn[0], after_sleep=1.2)
            self.next_frame()

        # Clicking Track/Proceed may open the map with a Proceed/Fast Travel button.
        self._handle_map_after_quest_click()
        return True

    def try_quest_fast_travel(self):
        """Open Quest Log -> Main Quest -> Proceed to fast travel to the nearest beacon if available."""
        self.info_set('Status', 'Fast Travel via Quest Log')
        self.log_info('Attempting fast travel via Quest Log')
        self.send_key('j', after_sleep=1.2)
        self.next_frame()
        self.click_relative(QUEST_TAB_X, QUEST_TAB_MAIN_Y, after_sleep=0.8)
        self.next_frame()

        btn_boxes = self.ocr(box=self.box_of_screen(0.58, 0.85, 0.99, 0.98), log=False)
        proceed_btn = self.find_boxes(btn_boxes, match=PROCEED_BUTTON_RE)
        if proceed_btn:
            self.click(proceed_btn[0], after_sleep=1.2)
            self.next_frame()
            return self._handle_map_after_quest_click()

        self.send_key('esc', after_sleep=0.8)
        return False

    def _handle_map_after_quest_click(self):
        """If the map opened after clicking Track/Proceed, click Proceed/Confirm and wait for world."""
        if self.in_playable_world():
            return True

        # If still on the Quest Log screen (e.g. inside a domain where map cannot open), close it.
        if self.ocr(box=self.box_of_screen(0.02, 0.02, 0.25, 0.12), match=MAIN_QUEST_HEADER_RE, log=False):
            self.send_key('esc', after_sleep=0.8)
            return self.in_playable_world()

        # Check for "前往" / "快速旅行" on the map panel bottom-right.
        map_btns = self.ocr(box=self.box_of_screen(0.75, 0.87, 0.99, 0.98), match=PROCEED_BUTTON_RE, log=False)
        if map_btns:
            self.log_info(f'Clicking map button: {map_btns[0].name}')
            self.click(map_btns[0], after_sleep=1.2)
            self.next_frame()
            # Confirm "是否快速旅行至附近信标并追踪目标" if it pops up.
            if self.wait_until(self.click_skip_dialog_confirm, time_out=2.5, raise_if_not_found=False):
                self.log_info('Confirmed fast travel to nearby beacon')
            elif self.click_confirm(timeout=1.5):
                self.log_info('Clicked confirm dialog for fast travel')
            self.wait_until(self.in_playable_world, time_out=25, raise_if_not_found=False)
            return True

        # Otherwise close quest/map UI back to the open world.
        for _ in range(3):
            if self.in_playable_world():
                return True
            self.send_key('esc', after_sleep=0.8)
            self.next_frame()
        return self.in_playable_world()

    def _try_interact_f(self, distance_m):
        f_box = self.find_one('pick_up_f_hcenter_vcenter', box=self.f_search_box, threshold=0.8)
        if not f_box:
            return False
        if self.calculate_color_percentage(f_white_color, f_box) < 0.5:
            return False

        # Skip special unwanted icon (e.g. Xinyao).
        icon_search = f_box.copy(
            x_offset=f_box.width * 2, width_offset=f_box.width * 4,
            height_offset=f_box.height * 2, y_offset=-f_box.height,
        )
        if self.find_one('pick_up_xinyao_icon', box=icon_search, threshold=0.8):
            return False

        # Skip blacklisted interactions (crafting benches, cooking pots, street eavesdrop, etc.).
        auto_pick = self.get_task_by_class(AutoPickTask)
        blacklist = (auto_pick.config.get('Pick Up Black List') if auto_pick else None) or DEFAULT_INTERACT_BLACKLIST
        if blacklist and self.find_f_with_text(blacklist):
            return False

        # Avoid talking to random passerby NPCs when still far (> 22m) from the quest objective.
        dialog_search = f_box.copy(
            x_offset=f_box.width * 3, width_offset=f_box.width * 2,
            height_offset=f_box.height * 2, y_offset=-f_box.height,
        )
        is_npc_dialog = bool(self.find_feature('dialog_3_dots', box=dialog_search, threshold=0.6))
        if is_npc_dialog and distance_m is not None and distance_m > 22:
            return False

        self._stop_all_movement()
        self.info_set('Status', 'Interacting (F)')
        self.log_info(f'Pressing F to interact (distance={distance_m}, npc_dialog={is_npc_dialog})')
        self.send_key('f', after_sleep=0.5)
        return True

    def find_minimap_quest_marker(self, frame=None):
        """Find the gold main-quest marker inside the minimap ring (excluding the central player arrow).

        Returns a Box in screen coordinates, or None if not found.
        """
        if getattr(self, '_mapless_trial', False):
            return None
        frame = self.frame if frame is None else frame
        if frame is None:
            return None
        mm_box = self.get_box_by_name('box_minimap')
        mm = mm_box.crop_frame(frame)
        if mm is None or mm.size == 0:
            return None

        mh, mw = mm.shape[:2]
        mm_hsv = cv2.cvtColor(mm, cv2.COLOR_BGR2HSV)
        mm_gold = cv2.inRange(mm_hsv, MINIMAP_GOLD_HSV_LOWER, MINIMAP_GOLD_HSV_UPPER)

        yy, xx = np.ogrid[:mh, :mw]
        cx, cy = mw / 2.0, mh / 2.0
        dist2 = (xx - cx) ** 2 + (yy - cy) ** 2
        r_inner = (min(mw, mh) * 0.14) ** 2
        r_outer = (min(mw, mh) * 0.58) ** 2
        ring_mask = (dist2 >= r_inner) & (dist2 <= r_outer)
        mm_gold_ring = np.where(ring_mask, mm_gold, 0).astype(np.uint8)

        kernel = np.ones((5, 5), np.uint8)
        mm_gold_dil = cv2.dilate(mm_gold_ring, kernel, iterations=1)
        num, _, stats, centroids = cv2.connectedComponentsWithStats(mm_gold_dil)

        best = None
        best_score = 0
        for i in range(1, num):
            x, y, bw, bh, area = stats[i]
            if area < 35 or bw > mw * 0.35 or bh > mh * 0.35:
                continue
            if not inside_minimap(mw, mh, x, y, bw, bh):
                continue
            patch_hsv = mm_hsv[y:y + bh, x:x + bw]
            white_px = int(np.count_nonzero(cv2.inRange(patch_hsv, WHITE_STAR_HSV_LOWER, WHITE_STAR_HSV_UPPER)))
            gold_px = int(np.count_nonzero(mm_gold_ring[y:y + bh, x:x + bw]))
            # Match either the standard gold+white-star marker or a story-domain gold '?' circle.
            if (white_px >= 4 and gold_px >= 16) or gold_px >= 42:
                score = gold_px + white_px * 2
                if score > best_score:
                    best_score = score
                    best = Box(mm_box.x + int(x), mm_box.y + int(y), int(bw), int(bh), name='main_quest_minimap')
        return best

    def find_world_quest_marker(self, frame=None):
        """Find the 3D in-world gold main-quest marker on screen (excluding HUD edges)."""
        if has_checklist(self._last_objective):
            if frame is None and getattr(self, '_checklist_target', None):
                return self._checklist_target
            return checklist_star(self.frame if frame is None else frame)
        return max(self.world_marker_candidates(frame), key=lambda pair: pair[0], default=(0, None))[1]

    def world_marker_candidates(self, frame=None):
        frame = self.frame if frame is None else frame
        if frame is None:
            return None
        h, w = frame.shape[:2]
        x1, y1, x2, y2 = int(w * 0.12), int(h * 0.10), int(w * 0.88), int(h * 0.78)
        roi = frame[y1:y2, x1:x2]
        if roi.size == 0:
            return None
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)
        gold = cv2.inRange(hsv, MINIMAP_GOLD_HSV_LOWER, MINIMAP_GOLD_HSV_UPPER)
        gold_dil = cv2.dilate(gold, np.ones((5, 5), np.uint8), iterations=1)
        num, _, stats, _ = cv2.connectedComponentsWithStats(gold_dil)

        min_dim = max(12, int(h * 0.015))
        max_dim = max(45, int(h * 0.065))
        for i in range(1, num):
            x, y, bw, bh, area = stats[i]
            if not (min_dim <= bw <= max_dim and min_dim <= bh <= max_dim):
                continue
            ratio = bw / max(bh, 1)
            if not (0.65 <= ratio <= 1.5):
                continue
            patch_hsv = hsv[y:y + bh, x:x + bw]
            white_px = int(np.count_nonzero(cv2.inRange(patch_hsv, WHITE_STAR_HSV_LOWER, WHITE_STAR_HSV_UPPER)))
            gold_px = int(np.count_nonzero(gold[y:y + bh, x:x + bw]))
            if white_px >= 12 and gold_px >= 30:
                score = gold_px + white_px * 2
                yield score, Box(x1 + int(x), y1 + int(y), int(bw), int(bh), name='main_quest_world')

    def _update_navigation_progress(self, now, distance_m):
        """Update progress timestamp based on objective distance decrease or real movement."""
        progressed = False
        if distance_m is not None:
            missing_s = now - self._no_marker_since if self._no_marker_since else 0.0
            if is_new_waypoint(self._last_distance_m, distance_m, missing_s):
                self.log_info(f'Quest waypoint jumped ({self._last_distance_m}m -> {distance_m}m); resetting distance baseline')
                self._best_distance = distance_m
                progressed = True
            elif self._best_distance is None or distance_m <= self._best_distance - (1 if distance_m <= 10 else 3):
                self._best_distance = distance_m
                progressed = True
            # On follow/escort objectives (e.g. "跟随白猫前进"), the moving target keeps
            # distance roughly constant while the character is actively moving through the world.
            elif (distance_m > 10 and FOLLOW_OBJECTIVE_RE.search(self._last_objective or '')
                  and self._nav_scene_moving()):
                self._best_distance = distance_m
                progressed = True
            self._last_distance_m = distance_m
        else:
            # Fallback when distance text isn't visible: compare minimap terrain patch.
            mm_box = self.get_box_by_name('box_minimap')
            mm = mm_box.crop_frame(self.frame)
            if mm is not None and mm.size > 0:
                small = cv2.resize(mm, (48, 48), interpolation=cv2.INTER_AREA)
                gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
                if self._last_minimap_patch is None:
                    self._last_minimap_patch = gray
                    progressed = True
                else:
                    diff = float(np.mean(cv2.absdiff(gray, self._last_minimap_patch)))
                    if diff >= 4.0:
                        self._last_minimap_patch = gray
                        progressed = True

        if progressed:
            self._last_progress_time = now
            self._last_unstuck_step = 0
        return progressed

    def _nav_scene_moving(self, threshold=5.5):
        """Return True if the central 3D scene changed enough to indicate actual character motion."""
        frame = self.frame
        if frame is None:
            return False
        h, w = frame.shape[:2]
        roi = frame[int(h * 0.20):int(h * 0.78), int(w * 0.25):int(w * 0.75)]
        if roi.size == 0:
            return False
        small = cv2.resize(roi, (96, 54), interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
        if self._last_nav_thumb is None:
            self._last_nav_thumb = gray
            return False
        diff = float(np.mean(cv2.absdiff(gray, self._last_nav_thumb)))
        self._last_nav_thumb = gray
        return diff >= threshold

    def _try_unstuck_maneuver(self, elapsed, elevation=None):
        """Escalating obstacle/terrain unstuck maneuvers before yielding to the player."""
        if elapsed >= 17 and self._last_unstuck_step < 4:
            self._last_unstuck_step = 4
            self._stop_all_movement()
            if elevation == 'up':
                self.log_info('Navigation stalled (17s, target above); trying wall-run climb')
                self.send_key_down('w')
                self.mouse_down(key='right')
                self.jump(after_sleep=0.2)
                self.sleep(1.3)
                self.mouse_up(key='right')
                self.send_key_up('w')
            else:
                self.log_info('Navigation stalled (17s); trying back-out + jump detour')
                self.send_key('s', down_time=1.0, after_sleep=0.15)
                self.jump(after_sleep=0.2)
            return True
        if elapsed >= 13 and self._last_unstuck_step < 3:
            self._last_unstuck_step = 3
            self.log_info('Navigation stalled (13s); trying back-out + right detour')
            self._stop_all_movement()
            self.send_key('s', down_time=0.8, after_sleep=0.15)
            self.send_key('d', down_time=0.4, after_sleep=0.15)
            self.middle_click(down_time=0.1, after_sleep=0.15)
            self.send_key_down('w')
            self.mouse_down(key='right')
            self.sleep(1.4)
            self.mouse_up(key='right')
            self.send_key_up('w')
            return True
        if elapsed >= 9 and self._last_unstuck_step < 2:
            self._last_unstuck_step = 2
            self.log_info('Navigation stalled (9s); trying back-out + left detour')
            self._stop_all_movement()
            self.send_key('s', down_time=0.8, after_sleep=0.15)
            self.send_key('a', down_time=0.35, after_sleep=0.15)
            self.middle_click(down_time=0.1, after_sleep=0.15)
            self.send_key_down('w')
            self.mouse_down(key='right')
            self.sleep(1.4)
            self.mouse_up(key='right')
            self.send_key_up('w')
            return True
        if elapsed >= 5 and self._last_unstuck_step < 1:
            self._last_unstuck_step = 1
            self.log_info('Navigation stalled (5s); trying drop/jump unstuck')
            if self.find_one('on_the_wall', threshold=0.65):
                self._stop_all_movement()
                self.send_key('x', down_time=0.1, after_sleep=0.4)
            else:
                self.jump(after_sleep=0.2)
            return True
        return False

    def _navigate_to_quest_objective(self, now, distance_m, elevation=None):
        self._update_navigation_progress(now, distance_m)
        stuck_timeout = float(self.config.get('Stuck Timeout (s)', 20))
        elapsed = now - self._last_progress_time

        if has_checklist(self._last_objective) and (distance_m is None or distance_m <= 12):
            approach_checklist(self, now, stuck_timeout, distance_m, getattr(self, "_checklist_target", None))
            return

        if FOLLOW_OBJECTIVE_RE.search(self._last_objective or ''):
            if not player_idle(self.executor):
                self._stop_all_movement()
                self._follow_track.anchor = None
                self.executor.sleep(.15)
                return
            self._follow_track.advance(self, now, distance_m, stuck_timeout)
            return

        if elapsed >= stuck_timeout:
            self._wait_for_player('stalled', distance_m)
            return

        if elevation is None and walk_corridor(self, distance_m):
            return

        if elevation is None and steer_past_obstacle(self, now, distance_m, stuck_timeout):
            return

        if self._try_unstuck_maneuver(elapsed, elevation=elevation):
            return

        # Grapple hook when available.
        if self._current_direction == 'w' and self.find_one('tool_teleport', threshold=0.75):
            self.send_key(self.key_config.get('Tool Key', 't'), after_sleep=1.5)
            return

        # Wall-climbing sprint.
        if self._current_direction == 'w' and self.find_one('on_the_wall', threshold=0.7):
            if not self._running_sprint:
                self.mouse_down(key='right')
                self._running_sprint = True
        elif self._running_sprint and not self.find_one('on_the_wall', threshold=0.7):
            self.mouse_up(key='right')
            self._running_sprint = False

        # Prefer minimap gold quest marker (works 360 degrees).
        mm_marker = self.find_minimap_quest_marker()
        if mm_marker is not None:
            self._no_marker_since = 0.0
            self.draw_boxes('main_quest_minimap', mm_marker, color='yellow')
            mm_box = self.get_box_by_name('box_minimap')
            direction_angle = calculate_angle_clockwise(mm_box, mm_marker)
            my_angle = self.get_my_angle()
            to_turn = self.get_angle_between(my_angle, direction_angle)
            self.info_set('Status', f'Navigating (angle={int(to_turn)}°)')
            self._solo_navigating = not self.in_team_and_world()
            try:
                self._current_direction, self._current_adjust, _ = self._navigate_based_on_angle(
                    to_turn, self._current_direction, self._current_adjust
                )
            finally:
                self._solo_navigating = False
            self.sleep(0.05)
            return

        # Fallback: 3D in-world gold marker (only when objective has a spatial distance, to avoid chasing lamps).
        world_marker = getattr(self, '_labeled_marker', None)
        if world_marker is None and distance_m is not None:
            world_marker = self.find_world_quest_marker()
        if world_marker is not None:
            self._no_marker_since = 0.0
            self.draw_boxes('main_quest_world', world_marker, color='yellow')
            cx = world_marker.center()[0]
            mid_x = self.width_of_screen(0.5)
            deadzone = self.width_of_screen(0.08)
            self.info_set('Status', 'Approaching marker')
            close_range = distance_m is not None and distance_m <= 12
            if cx < mid_x - deadzone:
                self._turn_and_walk('a', bounded=close_range)
            elif cx > mid_x + deadzone:
                self._turn_and_walk('d', bounded=close_range)
            elif close_range:
                self._stop_all_movement()
                self.send_key('w', down_time=0.35, after_sleep=0.1)
            else:
                self._steer_direction('w')
            self.sleep(0.1)
            return

        # Neither marker visible.
        if self._no_marker_since == 0.0:
            self._no_marker_since = now
        self._stop_all_movement()
        if distance_m is not None and distance_m <= 12:
            # Close to objective; gently step forward and check for F or trigger zone.
            self.info_set('Status', 'Searching nearby objective')
            self.send_key('w', down_time=0.4, after_sleep=0.2)
        else:
            self.info_set('Status', 'Searching quest marker')
            if now - self._no_marker_since >= max(8.0, stuck_timeout * 0.6):
                self._wait_for_player('marker', distance_m)
            else:
                self.sleep(0.3)

    def _steer_direction(self, direction):
        if self._current_direction != direction:
            self._stop_all_movement()
            self.send_key_down(direction)
            self._current_direction = direction

    def _turn_and_walk(self, turn_key, bounded=False):
        """Turn character slightly toward turn_key, recenter camera behind character, then walk forward."""
        self._stop_all_movement()
        self.send_key(turn_key, down_time=0.08, after_sleep=0.15)
        self.middle_click(down_time=0.1, after_sleep=0.15)
        if bounded:
            self.send_key('w', down_time=0.35, after_sleep=0.1)
        else:
            self.send_key_down('w')
            self._current_direction = 'w'
