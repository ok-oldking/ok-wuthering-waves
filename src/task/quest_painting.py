import re
from dataclasses import dataclass

from src.task.quest_story import player_idle


_PAINTING = re.compile(r'挂画|掛畫|絵画|그림|\b(?:painting|portrait|cuadro|pintura)\b', re.I)
_FORWARD = re.compile(r'快进|快進|fast[ -]?forward|早送り|빨리\s*감기|avance rápido', re.I)


def observe_painting(task, now):
    if not _PAINTING.search(task._last_objective or ''):
        return False
    if getattr(task, '_painting', None) is None:
        task._painting = PaintingDialogue()
    return task._painting.observe(task, now)


def painting_caption(task):
    controls = task.ocr(box=task.box_of_screen(.79, .018, .95, .083), log=False) or []
    key = next((b for b in controls if b.name.strip().upper() == 'Q'), None)
    if not key or not any(_FORWARD.fullmatch(b.name.strip()) and b.center()[0] > key.center()[0]
                          for b in controls):
        return None
    lines = task.ocr(box=task.box_of_screen(.25, .65, .75, .83), log=False) or []
    return ' '.join(b.name.strip() for b in lines if len(b.name.strip()) >= 2) or None


@dataclass
class PaintingDialogue:
    caption: str = ''
    confirmed: int = 0
    attempted: bool = False
    checked: float = 0.

    def observe(self, task, now):
        wait = task._manual_wait
        if now - self.checked < .35 or (wait and wait.reason != 'screen'):
            return False
        self.checked = now
        if not task._can_take_control() or not player_idle(task.executor):
            self.confirmed = 0
            return False
        caption = painting_caption(task)
        if not caption:
            self.confirmed = 0
            return False
        if caption != self.caption:
            self.caption = caption
            task._non_world_last_change = now
        if self.attempted or not task.config.get('Skip Dialog', True):
            self.confirmed = 0
            return False
        self.confirmed += 1
        if wait:
            wait.confirm(None)
        if self.confirmed >= 3:
            if not task._can_take_control() or not player_idle(task.executor):
                self.confirmed = 0
                return False
            self.attempted = True
            task._taking_control = wait is not None
            try:
                if not task.send_key('q'):
                    return False
                task.log_info('Fast-forwarding painting dialogue')
                task._non_world_last_change = now
            finally:
                task._taking_control = False
        task.executor.sleep(.36)
        return True
