import sys

from src.task.quest_handover import QuestHandover


def player_idle(executor):
    """Only inspect input activity while the tracked game window has focus."""
    if sys.platform != 'win32':
        return True
    import win32api

    window = executor.device_manager.hwnd_window
    if window is None or not window.is_foreground():
        return True
    elapsed = (win32api.GetTickCount() - win32api.GetLastInputInfo()) & 0xffffffff
    keys = (1, 2, 4, 13, 16, 18, 27, 32, *map(ord, 'WASDF'))
    return elapsed >= 2000 and not any(win32api.GetAsyncKeyState(key) & 0x8000 for key in keys)


class StoryHandover(QuestHandover):
    _skip_at_entry = False

    def _wait_for_player(self, reason, distance=None):
        if self._manual_wait is None:
            self._skip_at_entry = bool(self.find_skip())
        super()._wait_for_player(reason, distance)

    def _story_skip(self):
        if not self.config.get('Skip Dialog', True):
            return None
        skip = self.find_skip()
        if not skip:
            self._skip_at_entry = False
            return None
        if self._skip_at_entry:
            return None
        x, y = skip.center()
        if x > self.width_of_screen(0.12) or y > self.height_of_screen(0.22):
            return None
        # Letterboxed dialogue shifts the toolbar down from the normal HUD.
        toolbar = self.box_of_screen(0.82, 0.02, 0.99, 0.215)
        if any(self.find_one(name, box=toolbar, threshold=0.8)
               for name in ('btn_dialog_eye', 'btn_auto_play_dialog')):
            return skip
        frame = self.frame
        h, w = frame.shape[:2]
        if frame[:h // 14].mean() > 12 or frame[-h // 14:, :w // 2].mean() > 12:
            return None
        captions = self.ocr(box=self.box_of_screen(0.22, 0.64, 0.78, 0.81), log=False)
        if any(len((line.name or '').strip()) >= 4 for line in captions or []):
            return skip
        return None

    def _observe_player(self, now):
        wait = self._manual_wait
        if not self._can_take_control() or not player_idle(self.executor):
            wait.confirm(None)
            self.executor.sleep(0.45)
            return
        skip = self._story_skip()
        if not skip:
            return super()._observe_player(now)
        if wait.confirm(('story', skip.name)) and self._can_take_control() and player_idle(self.executor):
            self._taking_control = True
            try:
                # Reuse SkipBaseTask's confirmation and subsequent dialogue flow.
                self.check_skip()
            finally:
                self._taking_control = False
        if self._manual_wait is not None:
            self.executor.sleep(0.45)

    def try_click_skip(self):
        if not self._taking_control or self._manual_wait is None:
            return super().try_click_skip()
        skip = self._story_skip()
        if not skip or not self._can_take_control() or not player_idle(self.executor):
            return False
        if not self.click_box(skip, after_sleep=0):
            return False
        self._control_taken()
        self._reset_stuck_tracking()
        self._cached_hud = ('', None, None)
        self._last_ocr_time = 0.0
        self.sleep(0.2)
        return True

    def skip_confirm(self):
        # check_skip also probes for a leftover confirmation when no click was
        # made. A cancelled or unsuccessful takeover must stay observation-only.
        if self._manual_wait is not None:
            return False
        return super().skip_confirm()

    def _notification_images(self, images=None, screenshot=False):
        # Key and mouse events invalidate the capture before notification.
        frames = super()._notification_images(images, screenshot)
        if screenshot and not frames and getattr(self, '_quest_frame', None) is not None:
            return [self._quest_frame.copy()]
        return frames
