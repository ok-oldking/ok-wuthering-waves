from dataclasses import dataclass

from src.task.quest_exploration import labeled_exploration_marker


@dataclass
class ManualWait:
    reason: str
    objective: str
    distance: int | None
    had_prompt: bool
    sample: tuple | None = None
    count: int = 0

    def confirm(self, sample):
        if sample is None or sample != self.sample:
            self.count = 0
        self.sample = sample
        if sample is not None:
            self.count += 1
        return self.count >= 3


class QuestHandover:
    """Keep scheduler ownership while yielding gameplay input to the player."""

    _manual_wait = None
    _taking_control = False

    def _can_take_control(self):
        return (self.enabled and not self.paused and not self.executor.paused
                and self.executor.current_task is self)

    def _has_prompt(self):
        return bool(self.find_one('pick_up_f_hcenter_vcenter', box=self.f_search_box, threshold=0.8))

    def _wait_for_player(self, reason, distance=None):
        if self._manual_wait is not None:
            return
        self._stop_all_movement()
        self._manual_wait = ManualWait(reason, self._last_objective, distance, self._has_prompt())
        if reason == 'marker':
            message = self.tr('Quest marker lost. Move toward the objective. Control will resume automatically.')
        elif reason == 'combat':
            message = self.tr('Revive your character. Control will resume automatically.')
        elif reason == 'screen':
            message = self.tr('Complete the current screen. Control will resume automatically.')
        else:
            message = self.tr('Move past the obstacle toward the objective. Control will resume automatically.')
        self.info_set('Status', self.tr('Waiting for player'))
        self.log_warning(message)
        self.notification(message, title=self.tr('Main Quest Stuck - Manual Takeover Needed'),
                          error=False, tray=True, screenshot=True)

    def _recovery_sample(self, wait):
        if (not self.in_playable_world() or not self.is_main_quest_tracked()
                or self.find_one('revive_confirm_hcenter_vcenter', threshold=0.8)):
            return None
        objective, distance, elevation = self.read_quest_hud()
        if not objective:
            return None
        self._labeled_marker = None
        if distance is None:
            self._labeled_marker, distance = labeled_exploration_marker(self, objective)
        marker = self.find_minimap_quest_marker()
        if marker is None and distance is not None:
            marker = self._labeled_marker or self.find_world_quest_marker()
        prompt = self._has_prompt() and (distance is None or distance <= 5)
        if marker is None and not prompt:
            return None
        changed = wait.objective and self._is_new_objective(objective, wait.objective)
        closer = (distance is not None and wait.distance is not None
                  and wait.distance - distance >= (1 if distance <= 2 else 3))
        if not (changed or closer or (prompt and not wait.had_prompt)
                or wait.reason in ('screen', 'combat') or (wait.reason == 'marker' and marker is not None)):
            return None
        # Require the player to settle, including when looking around without moving.
        position = tuple(int(v // self.height_of_screen(0.04)) for v in marker.center()) if marker else None
        return self._normalize_objective_text(objective), distance, elevation, prompt, position

    def _observe_player(self, now):
        wait = self._manual_wait
        sample = self._recovery_sample(wait) if self._can_take_control() else None
        if wait.confirm(sample) and self._can_take_control():
            _, distance, elevation, prompt, position = sample
            self._reset_stuck_tracking(now)
            self._cached_hud = ('', None, None)
            self._last_ocr_time = 0.0
            self._untracked_ticks = 0
            self._taking_control = True
            try:
                if prompt and self._try_interact_f(distance):
                    return
                if position is not None and self._can_take_control():
                    self._navigate_to_quest_objective(now, distance, elevation)
            finally:
                self._taking_control = False
        if self._manual_wait is not None:
            # BaseWWTask.sleep can collect a monthly card. Waiting must be passive.
            self.executor.sleep(0.45)

    def sleep_check(self):
        if self._manual_wait is None:
            super().sleep_check()

    def _control_taken(self):
        if not self._taking_control or self._manual_wait is None or not self._can_take_control():
            return
        self._manual_wait = None
        self._taking_control = False
        message = self.tr('Automatic control restored. Main quest continues.')
        self.notification(message, title=self.tr('🧭 Auto Main Quest'),
                          error=False, tray=True, screenshot=True)
        self.info_set('Status', 'Running')
        self.log_info(message)

    def send_key(self, key, down_time=0.02, interval=-1, after_sleep=0):
        if not self._taking_control:
            return super().send_key(key, down_time, interval, after_sleep)
        if not self._can_take_control():
            return False
        sent = super().send_key(key, down_time, interval)
        if sent:
            self._control_taken()
            if after_sleep:
                self.sleep(after_sleep)
        return sent

    def send_key_down(self, key, after_sleep=0):
        if self._taking_control and not self._can_take_control():
            return
        super().send_key_down(key)
        self._control_taken()
        if after_sleep:
            self.sleep(after_sleep)
