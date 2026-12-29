"""Bounded lateral corrections while following a moving quest marker."""
from dataclasses import dataclass

import cv2
import numpy as np

from src.task.quest_escort import FollowTrack
from src.task.quest_follow import follow_marker
from src.task.quest_story import player_idle


@dataclass
class EscortSteering(FollowTrack):
    anchor: tuple | None = None
    attempts: int = 0
    blocked_distance: int | None = None

    def _stationary_side(self, task, now, distance):
        if (task._current_direction != 'w' or distance is None or distance <= 4
                or self.close or self.rejected):
            self.anchor = None
            return None
        frame = task.frame
        marker = follow_marker(frame)
        if not marker:
            self.anchor = None
            return None
        h, w = frame.shape[:2]
        x, y = marker.center()
        # Ignore the running animation and HUD. Compare the environment against
        # a fixed reference, so slow walking still accumulates visible motion.
        view = frame[int(.19*h):int(.72*h), int(.18*w):int(.82*w)]
        gray = cv2.cvtColor(cv2.resize(view, (80, 48), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
        gray[:, 30:50] = 0
        if self.anchor is not None:
            started, old_distance, old_x, old_y, old_view = self.anchor
            if (old_distance == distance and abs(x - old_x) <= .018*w and abs(y - old_y) <= .025*h
                    and np.mean(cv2.absdiff(gray, old_view)) < 5):
                if now - started >= 2.0 and abs(x - w/2) > .035*w:
                    return 'd' if x > w/2 else 'a'
                return None
        self.anchor = now, distance, x, y, gray
        return None

    def advance(self, task, now, distance, timeout):
        if (self.blocked_distance is not None and distance is not None
                and distance <= self.blocked_distance - 2):
            self.attempts = 0
            self.blocked_distance = None
        durations = (.20, .36, .55)
        if (self.attempts < len(durations) and now - task._last_progress_time < timeout
                and (side := self._stationary_side(task, now, distance))):
            task._stop_all_movement()
            self.anchor = None
            if not task._can_take_control() or not player_idle(task.executor):
                return
            duration = durations[self.attempts]
            task.log_info(f'Blocked following quest star at {distance}m: {side} for {duration}s')
            if task.send_key(side, down_time=duration, after_sleep=.08):
                self.attempts += 1
                self.blocked_distance = distance
                task._last_ocr_time = 0.0
            # Reacquire on the next step so combat, dialogue and stop take priority.
            return
        super().advance(task, now, distance, timeout)
