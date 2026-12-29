"""Quest combat for a single playable character without switchable party slots."""
import re
import time

import cv2

from src.task.quest_story import StoryHandover, player_idle


_FIGHT = re.compile(r'击败|擊敗|消灭|消滅|清除敌|清除敵|打倒|战胜|戰勝|歼灭|殲滅|\b(?:defeat|eliminate|slay|kill)\b', re.I)


def fight_distance(hud):
    objective, distance, _ = hud
    return distance if _FIGHT.search(objective or '') else None


def enemy_bar_x(frame):
    """Find a horizontal red bar even when a quest star splits its fill."""
    h, w = frame.shape[:2]
    left = int(.09 * w)
    crop = frame[:int(.78 * h), left:w - left]
    mask = cv2.inRange(crop, (55, 55, 174), (76, 85, 225))
    # Bridge a star-sized gap, but still require substantial red on the row.
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (max(3, int(.035 * h)) | 1, 1))
    joined = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
    bars = []
    for x, y, width, height, area in cv2.connectedComponentsWithStats(joined)[2][1:]:
        if not (.0025 * h <= height <= .012 * h and max(6 * height, .038 * h) <= width <= .21 * h):
            continue
        if area >= width * height * .78 and cv2.countNonZero(mask[y:y+height, x:x+width]) >= width * height * .42:
            bars.append((left + x + width / 2) / w)
    return min(bars, key=lambda x: abs(x - .5), default=None)


class SoloQuestCombat(StoryHandover):
    _solo_navigating = False

    def in_combat(self, target=False):
        # BaseWWTask's navigation waits call the party loader even in solo trials.
        if self._solo_navigating:
            return self.config.get('Auto Combat', True) and self._in_solo_combat(passive=True)
        return super().in_combat(target)

    def _solo_lock_visible(self):
        # CombatCheck.has_target's extended fallback can send Esc. While waiting,
        # only inspect the normal lock HUD without invoking any recovery actions.
        if self.is_browser():
            return self.cloud_has_target()
        names = self.get_target_names()
        box = self.find_best_match_in_box(self.get_box_by_name(names[0]).scale(1.1),
                                          list(names), threshold=.6)
        return bool(box and box.name == names[0])

    def _in_solo_combat(self, passive=False):
        if self.check_health_bar() or (self._solo_lock_visible() if passive else self.has_target()):
            return True
        if not self.is_main_quest_tracked():
            return False
        hud = self._read_quest_hud_cached(time.monotonic(), interval=.35)
        if not _FIGHT.search(hud[0] or '') or (hud[1] is not None and hud[1] > 30):
            return False
        return enemy_bar_x(self.frame) is not None or bool(self.ocr_lv_text())

    def _observe_player(self, now):
        if not self._can_take_control() or not player_idle(self.executor):
            self._manual_wait.confirm(None)
            self.executor.sleep(.25)
            return
        if (not self.config.get('Auto Combat', True) or self.in_team_and_world()
                or not self.is_solo_trial_playable()
                or self.find_one('revive_confirm_hcenter_vcenter', threshold=.8)
                or not self._in_solo_combat(passive=True)):
            return super()._observe_player(now)
        # A fight can start while the player stands still. Do not send the
        # navigation input that would otherwise acknowledge a changed objective.
        if self._manual_wait.confirm(('solo combat',)):
            locked = self._solo_lock_visible()
            if self._can_take_control() and player_idle(self.executor):
                self._taking_control = True
                try:
                    sent = self.click() if locked else self.middle_click()
                    if sent:
                        self._control_taken()
                finally:
                    self._taking_control = False
                if self._manual_wait is None:
                    self._reset_stuck_tracking()
                    self._run_solo_trial_combat(lock_attempted=not locked)
                    self._reset_stuck_tracking()
                    return
        self.executor.sleep(.18)

    def _solo_skill_ready(self, name):
        # Party cooldown bookkeeping requires get_current_char().index. Reuse
        # the same slot OCR directly when the solo character has no party index.
        if name == 'liberation' and not self.box_highlighted(name):
            return False
        for slot, x1, x2 in self.CD_OCR_SLOTS:
            if name == slot:
                return not self._cd_ocr_text(self._cd_ocr_relative_x(x1), .86,
                                             self._cd_ocr_relative_x(x2), .93)
        return False

    def _run_solo_trial_combat(self, max_duration=90.0, lock_attempted=False):
        self.info_set('Status', 'Solo Combat')
        self.log_info('Entering solo quest combat')
        start = last_enemy = time.monotonic()
        next_lock = start + .9 if lock_attempted else start
        missing_hud = None
        skills = ('resonance', 'echo', 'liberation')
        step = 0
        if lock_attempted:
            self.executor.sleep(.15)
        while self._can_take_control() and time.monotonic() - start < max_duration:
            self.next_frame()
            now = time.monotonic()
            if self.find_one('revive_confirm_hcenter_vcenter', threshold=.8):
                self._wait_for_player('combat')
                return
            if self.in_team_and_world() or self.find_skip():
                break
            if not self.is_solo_trial_playable():
                # Liberation/echo animations can hide the entire HUD for seconds.
                missing_hud = missing_hud or now
                if now - missing_hud >= 5:
                    break
                self.executor.sleep(.12)
                continue
            missing_hud = None
            locked = self._solo_lock_visible()
            if not locked and not self._in_solo_combat(passive=True):
                if now - last_enemy >= 2:
                    break
                self.executor.sleep(.12)
                continue
            last_enemy = now
            if not self._can_take_control():
                return
            if not player_idle(self.executor):
                self.executor.sleep(.15)
                continue
            if self.f_break():
                continue
            if not locked and now >= next_lock:
                self.target_enemy(wait=False)
                next_lock = now + 1.2
                self.executor.sleep(.18)
                continue
            distance = fight_distance(self._read_quest_hud_cached(now, interval=.45))
            if step % 2 == 0 and ((distance is not None and distance > 5)
                                  or (distance is None and not locked)):
                x = .5 if locked else enemy_bar_x(self.frame)
                if x is not None:
                    direction = 'a' if x < .33 else 'd' if x > .67 else 'w'
                    self.send_key(direction, down_time=.32, after_sleep=.04)
                    self._last_ocr_time = 0.0
                    step += 1
                    continue
            skill = skills[(step // 2) % len(skills)]
            if step % 2 and self._solo_skill_ready(skill):
                key = getattr(self, f'get_{skill}_key')()
                self.send_key(key, after_sleep=.15)
            else:
                self.click(after_sleep=.12)
            step += 1
        self._last_ocr_time = 0.0
        self.log_info(f'Solo quest combat observation ended after {time.monotonic()-start:.1f}s, actions={step}')
