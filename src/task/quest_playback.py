import re
from dataclasses import dataclass

import cv2
import numpy as np

from src.task.quest_dialogue import has_dialogue_toolbar
from src.task.quest_story import player_idle


_PAINTING = re.compile(r'挂画|掛畫|絵画|그림|\b(?:painting|portrait|cuadro|pintura)\b', re.I)
_FORWARD = re.compile(r'快进|快進|fast[ -]?forward|早送り|빨리\s*감기|avance rápido', re.I)


def observe_playback(task, now):
    if getattr(task, '_playback', None) is None:
        task._playback = StoryPlayback()
    return task._playback.observe(task, now)


def fast_forward_key(frame):
    """The white keycap survives OCR losing the single letter on a dark stage."""
    if frame is None:
        return False
    h, w = frame.shape[:2]
    x, y, r = w - round(.309*h), round(.05*h), round(.011*h)
    if r < 4:
        return False
    patch = frame[y-r:y+r, x-r:x+r, :3]
    margin = r // 3
    white = np.all(patch > 205, axis=2)
    return (.48 < white.mean() < .9 and white[:margin].mean() > .68
            and white[-margin:].mean() > .68 and
            np.all(patch[margin:-margin, margin:-margin] < 160, axis=2).mean() > .12)


def continue_prompt(frame):
    if frame is None:
        return False
    h, w = frame.shape[:2]
    if (frame[:h//14].mean() > 12 or frame[-h//14:, :w//2].mean() > 12
            or not has_dialogue_toolbar(frame, round(.17*h))):
        return False
    # White downward chevron underneath the caption, with a hollow centre.
    x, y, r = w//2, round(.839*h), round(.013*h)
    if r < 4:
        return False
    patch = cv2.resize(frame[y-r:y+r, x-r:x+r, :3], (28, 28))
    white = np.all(patch > 210, axis=2)
    return (white[11:16, 5:11].sum() >= 7 and white[11:16, 17:23].sum() >= 7
            and white[16:21, 12:16].sum() >= 5 and not white[8:13, 12:16].any()
            and white.mean() < .20)


def playback_prompt(task):
    frame = getattr(task, 'frame', None)
    keycap = fast_forward_key(frame)
    if continue_prompt(frame):
        if task.find_skip():
            return None
        action = 'space'
    elif keycap or _PAINTING.search(task._last_objective or ''):
        controls = task.ocr(box=task.box_of_screen(.79, .018, .95, .083), log=False) or []
        key = next((b for b in controls if b.name.strip().upper() == 'Q'), None)
        if not (keycap or key):
            return None
        key_x = key.center()[0] if key else frame.shape[1] - .309 * frame.shape[0]
        if not any(_FORWARD.fullmatch(b.name.strip()) and b.center()[0] > key_x for b in controls):
            return None
        action = 'q'
    else:
        return None
    lines = task.ocr(box=task.box_of_screen(.25, .65, .75, .83), log=False) or []
    caption = ' '.join(b.name.strip() for b in lines if len(b.name.strip()) >= 2)
    return (action, caption) if caption else None


@dataclass
class StoryPlayback:
    caption: str = ''
    confirmed: int = 0
    fast_forwarded: bool = False
    last_page: str = ''
    candidate: tuple | None = None
    checked: float = 0.

    def observe(self, task, now):
        wait = task._manual_wait
        if now - self.checked < .35:
            return False
        self.checked = now
        if not task._can_take_control() or not player_idle(task.executor):
            self.confirmed = 0
            return False
        prompt = playback_prompt(task)
        if not prompt:
            self.confirmed = 0
            return False
        action, caption = prompt
        if caption != self.caption:
            self.caption = caption
            task._non_world_last_change = now
        attempted = self.fast_forwarded if action == 'q' else self.last_page == caption
        if attempted or not task.config.get('Skip Dialog', True):
            self.confirmed = 0
            return False
        candidate = (action, caption if action == 'space' else '')
        if self.candidate != candidate:
            self.candidate = candidate
            self.confirmed = 0
        self.confirmed += 1
        if wait:
            wait.confirm(None)
        if self.confirmed >= 3:
            if not task._can_take_control() or not player_idle(task.executor):
                self.confirmed = 0
                return False
            if action == 'q':
                self.fast_forwarded = True
            else:
                self.last_page = caption
            task._taking_control = wait is not None
            try:
                if not task.send_key(action):
                    return False
                task.log_info('Requested story fast-forward' if action == 'q' else 'Advanced story page')
                task._non_world_last_change = now
            finally:
                task._taking_control = False
        task.executor.sleep(.36)
        return True
