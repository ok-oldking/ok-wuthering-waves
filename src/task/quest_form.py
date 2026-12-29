"""Solo quest fights where the echo replaces the regular skill bar."""
import re
import time

from src.task.quest_combat import SoloQuestCombat, _FIGHT


_END_FORM = re.compile(r'结束|結束|終了|종료|end|finish|finalizar|terminar', re.I)


class SoloFormCombat(SoloQuestCombat):
    def _in_echo_form(self):
        # During transformation the echo slot reads End. Its keycap can be
        # invisible or read as zero, and pressing the key cancels the form.
        area = self.box_of_screen(.912, .907, .98, .969)
        return any(_END_FORM.fullmatch((b.name or '').strip())
                   and abs(b.center()[0] - self.width_of_screen(.945)) < self.width_of_screen(.022)
                   and b.center()[1] < self.height_of_screen(.945)
                   for b in self.ocr(box=area, log=False) or [])

    def _in_solo_combat(self, passive=False):
        if super()._in_solo_combat(passive=passive):
            return True
        if not self.is_main_quest_tracked():
            return False
        # Only supplement the normal target checks for an active combat goal.
        objective, distance, _ = self._read_quest_hud_cached(time.monotonic(), interval=.35)
        return (bool(_FIGHT.search(objective or '')) and (distance is None or distance <= 30)
                and self._in_echo_form())

    def _solo_skill_ready(self, name):
        # Keep basic attacks and the existing target lock loop running while
        # all three skill buttons are replaced, even with no visible HP bar.
        return not self._in_echo_form() and super()._solo_skill_ready(name)
