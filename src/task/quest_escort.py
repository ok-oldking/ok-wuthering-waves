from dataclasses import dataclass

from src.task.quest_follow import follow_marker


@dataclass
class FollowTrack:
    last_distance: int | None = None
    farther: int = 0
    rejected: str | None = None
    close: bool = False
    turned: bool = False
    last_key: str | None = None

    def direction(self, marker, width, height, distance):
        if distance is not None:
            was_close = self.close
            self.close = distance <= (4 if was_close else 3)
            if not was_close and self.last_distance is not None and distance != self.last_distance:
                if distance > self.last_distance:
                    self.farther += 1
                else:
                    self.farther = 0
                    self.rejected = None
            self.last_distance = distance
        if self.close or marker is None:
            self.farther = 0
            return None
        x, y = marker.center()
        dx = x / width - .5
        # A star above the companion's head projects well off the centre
        # even when the companion is directly ahead and just a few metres away.
        if abs(dx) > (.17 if y < .48 * height else .085):
            key = 'a' if dx < 0 else 'd'
        else:
            key = 's' if y / height > .63 else 'w'
        if self.farther >= 2:
            self.rejected = self.last_key
            self.farther = 0
        if self.rejected == key:
            return None
        self.last_key = key
        return key

    def advance(self, task, now, distance, timeout):
        marker = follow_marker(task.frame)
        key = self.direction(marker, task.width_of_screen(1), task.height_of_screen(1), distance)
        if self.close:
            task._last_progress_time = now
            task._best_distance = None
            self.turned = False
            self.rejected = None
        elif now - task._last_progress_time >= timeout:
            task._wait_for_player('stalled' if marker else 'marker', distance)
            return
        if key is None:
            task._stop_all_movement()
            task.sleep(.16)
            return
        x, y = marker.center()
        if key != task._current_direction:
            task.log_info(f'Following quest star ({x}, {y}), {distance}m via {key}')
        # A low, sideways arrow indicates a target behind the camera. Turn once
        # and reacquire it before walking, without the usual blind forward step.
        if not self.turned and key in ('a', 'd') and (y >= task.height_of_screen(.58)
                or abs(x - task.width_of_screen(.5)) > task.width_of_screen(.27)):
            task._stop_all_movement()
            if task.send_key(key, down_time=.15, after_sleep=.08):
                self.turned = True
                task.middle_click(after_sleep=.22)
            return
        task._steer_direction(key)
        task.sleep(.06)
