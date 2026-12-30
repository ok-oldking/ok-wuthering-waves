import time
import base64

import cv2
import numpy as np

from src.char.BaseChar import BaseChar, SwitchPriority
from src.char.dynamic_rotation import healer_renewal_needed


class Lumi(BaseChar):
    MODE_MIN_SCORE = 0.60
    MODE_MIN_MARGIN = 0.15
    # 사용자 제공 E 아이콘의 이진 윤곽 템플릿 (외부 파일 불필요)
    MODE_TEMPLATES = {'red': 'iVBORw0KGgoAAAANSUhEUgAAAEIAAAA7CAAAAADqEgM9AAABY0lEQVRIDaXBCXKDMAAEMO3/H701hDQcps0MUjwWj8Vj8Vg8Fo/FY/FYPBaPxWPxWDwWj8VU42sxU/G1mCnxrZgpMVWhsRMTRUzUEEcxUUOc1UscxEQNcVSbOIqrWsVH/YqTuKpVvNVHnMVFbWJRe3ERF7UJ6iCu4qJIEdReTMRZDVGE2omZOCtCEeojpuKsCEVQbzEXB7UKilCbuBG/6i2GIoZaxJ14qZ1YFLEocSuoo1jVIv4T1Ef8qlX8Ixa1iqNaxZ9iVas4qVX8ITa1iLNaxa14q1Wc1EvciI9axFm9xFTs1CoO6i1m4qAW8VZHcRUnRazqKKbirIih9uJOXJQY6i3+EhdFUIv4T1yVUEP8L66KKOILsdNYFKkhvhA7NYTaxBfio4agXuIbsVexqFUMjaHiRhxUDLWIVa3iRkzVEC81xJ2YK+KlhrgTcyU2tYgbcaNiU6FiLm40ThpT8Vg89gP4FmA8gpmLfQAAAABJRU5ErkJggg==', 'yellow': 'iVBORw0KGgoAAAANSUhEUgAAAEIAAAA7CAAAAADqEgM9AAABnUlEQVRIDaXBCXLbCAAEMfT/Hz2rw4ktkpG2ykB+Lb+WX8uv5d/mRa7lX+YkV3JhMmeZHOVsZC5kcpCzkbmQkVc5m8yVjLzK2WQuZTnItbmUs1yav2L+ykkuzZc8zJec5Mp8iQnzlJNcmaeYm5inHOXCPMU8ZJ5ylAvzlHmKecpBzuYp5kvMQw5yNg8xf2We8ion85T5FvOQVzmZh5gfYh7yIkfzEPNTmLu8yNkI8yoMeZV/mZNcycHkZq7kbvJDDuZ/yA85mIfmrHnKDzmYu8xZ5i4/5WDuMn80X2Ju8lOOhpgvMU9hyE85GmGecjMPYchPORq5mYcs85CbyYucLHdzF4u5yzJ5kZNlMXeZmLssJ7mymJsYmbtMjnJhZG5ixBCTo1wYmZsMMcTIQS6MGDHEECMHuTBixNxkyJCDnA25WcxNJjcjBzkb+TJ3+WNykLPJH3OXv5aDnC3f5iZ/LQc5W77NTb4tr3K2fJubfFte5YO5yRv5YMg7+WDIO/lk5J18MvJOPpm8lU8mb+Wj5a18tLyVX8uv5dfya/8BCjCSPF6s/wgAAAAASUVORK5CYII='}
    # 근거리 중심 퀵스왑: 질주/강공격/수동 회피 입력을 사용하지 않는다.
    FIELD_TIME_OUT = 14.0
    MELEE_SLICE = 3.5
    ATTACK_INTERVAL = 0.10
    ATTACK_BLOCK = 0.25
    MIN_SKILL_INTERVAL = 0.80
    SKILL_CONFIRM_TIME = 0.75
    SKILL_SETTLE_TIME = 0.15
    QUICKSWAP_ENABLED = True
    MIN_FIELD_FOR_SWAP = 1.10
    MIN_QUICK_INTERVAL = 2.0
    RETURN_WINDOW = 3.0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._mode_templates = {
            mode: cv2.imdecode(np.frombuffer(base64.b64decode(data), dtype=np.uint8),
                               cv2.IMREAD_GRAYSCALE)
            for mode, data in self.MODE_TEMPLATES.items()
        }
        self._clear_rotation()

    @staticmethod
    def _icon_mask(image):
        lo = image.min(axis=2)
        hi = image.max(axis=2)
        return ((lo >= 205) & (hi.astype(np.int16) - lo <= 50)).astype(np.uint8) * 255

    def _read_mode(self):
        # 활성 캐릭터의 HUD만 판정. 화면 우측/하단 기준으로 해상도 보정.
        in_team, index, _ = self.task.in_team()
        if not in_team or index != self.index:
            return None
        frame = self.task.frame
        if frame is None or frame.ndim != 3 or frame.shape[2] < 3:
            return None
        h, w = frame.shape[:2]
        scale = h / 1080.0
        x1, x2 = round(w - 341 * scale), round(w - 255 * scale)
        y1, y2 = round(926 * scale), round(1005 * scale)
        if x1 < 0 or x2 > w or y2 > h or x2 <= x1 or y2 <= y1:
            return None
        roi = cv2.resize(frame[y1:y2, x1:x2, :3], (86, 79), interpolation=cv2.INTER_LINEAR)
        mask = self._icon_mask(roi)
        scores = {mode: float(cv2.minMaxLoc(cv2.matchTemplate(
            mask, template, cv2.TM_CCOEFF_NORMED))[1])
            for mode, template in self._mode_templates.items()}
        ranked = sorted(scores, key=scores.get, reverse=True)
        best, other = ranked
        if scores[best] >= self.MODE_MIN_SCORE and scores[best] - scores[other] >= self.MODE_MIN_MARGIN:
            return best
        return None

    def _refresh_mode(self):
        mode = self._read_mode()
        if mode != self.lumi_mode:
            self._set_mode(mode, 'E 아이콘 이미지 판정')
        return mode

    def _clear_rotation(self):
        self.lumi_mode = None
        self.last_skill = float('-inf')
        self._last_quick = float('-inf')
        self._return_until = 0.0

    def reset_state(self):
        super().reset_state()
        self._clear_rotation()

    def _set_mode(self, mode, reason):
        self.lumi_mode = mode
        self.logger.info(f'루미 v14: 인식 모드={mode}, 근거={reason}')

    def get_switch_priority(self, current_char=None, has_intro=False,
                            target_low_con=False):
        base = super().get_switch_priority(current_char, has_intro, target_low_con)
        # Return is a preference, not an override of intro or support renewal.
        if (base == SwitchPriority.NORMAL and self.QUICKSWAP_ENABLED
                and not has_intro and not target_low_con
                and current_char is not None and current_char is not self
                and not self.is_current_char
                and time.monotonic() < self._return_until
                and not self.task._target_has_switch_cd(self)
                and not healer_renewal_needed(self, current_char)):
            return SwitchPriority.HIGH
        return base

    def _finish(self):
        self._return_until = 0.0
        self.switch_next_char()
        return not self.is_current_char

    def _switch_if_full(self):
        self.check_combat()
        self.task.next_frame()
        if self.is_con_full():
            self.logger.info('루미 v14: 협주 완료, 즉시 교체 요청')
            self._finish()
            # 선택 가능한 대상이 없으면 공통 함수가 평타 후 반환한다.
            return True
        return False

    def _attack(self, duration):
        if self._switch_if_full():
            return True
        self.continues_normal_attack(duration, interval=self.ATTACK_INTERVAL,
                                     until_con_full=True)
        return self._switch_if_full()

    def _try_quick(self, reason):
        if self._switch_if_full():
            return True
        if (not self.QUICKSWAP_ENABLED
                or time.monotonic() - self._last_quick < self.MIN_QUICK_INTERVAL
                or self.time_elapsed_accounting_for_freeze(self.last_perform) < self.MIN_FIELD_FOR_SWAP):
            return False
        target = self.task._choose_switch_target(self, False)
        if (not target or target == self or self.task._target_has_switch_cd(target)
                or target.healer_full_con_switch_locked() or target.wait_switch()):
            return False
        # 공통 교체 함수가 실제 대상, 협주, 버프, 캐릭터 상태를 처리한다.
        self._last_quick = time.monotonic()
        self._return_until = self._last_quick + self.RETURN_WINDOW
        self.logger.info(f'루미 v14: 퀵스왑 요청, 이유={reason}, 후보={target}')
        self.switch_next_char()
        if not self.is_current_char:
            return True
        self._return_until = 0.0
        return False

    def _use_enhanced_skill(self):
        previous = self.lumi_mode
        self.last_skill = time.monotonic()
        self.send_resonance_key(down_time=0.10)
        self.record_resonance_use()
        self.sleep(self.SKILL_SETTLE_TIME)
        end = self.last_skill + self.SKILL_CONFIRM_TIME
        expected = {'red': 'yellow', 'yellow': 'red'}.get(previous)
        stable = 0
        while time.monotonic() < end:
            if self._switch_if_full():
                return True
            mode = self._refresh_mode()
            if expected is not None and mode == expected:
                stable += 1
                if stable >= 2:
                    self.logger.info(f'루미 v14: 강화 E 전환 확인 {previous}->{mode}')
                    # 강화 후퇴로 1돌의 스태미나 회복을 활용하고 퇴장.
                    if mode == 'yellow':
                        return self._try_quick('강화 후퇴 후 근거리 복귀 준비')
                    # 강화 돌진으로 근거리에 들어왔으면 평타를 이어간다.
                    return False
            else:
                stable = 0
            self.sleep(0.05)
        # 모드가 확인되지 않으면 강제 교체/추가 E 입력을 하지 않는다.
        self.logger.debug('루미 v14: E 전환 미확인, 평타 복귀')
        return self._attack(self.ATTACK_BLOCK)

    def do_perform(self):
        self._return_until = 0.0
        self.task.next_frame()
        self._refresh_mode()
        if self._switch_if_full():
            return
        if self.has_intro:
            self.wait_intro(time_out=0.45, click=True)
        elif self.flying():
            self.wait_down(click=True)
        if self._switch_if_full():
            return
        start = time.monotonic()
        deadline = start + self.FIELD_TIME_OUT
        liberation_attempted = False
        while time.monotonic() < deadline:
            if self._switch_if_full():
                return
            mode = self._refresh_mode()
            if (not liberation_attempted and self.task.use_liberation
                    and self.liberation_available()):
                liberation_attempted = True
                self.click_liberation(send_click=True, wait_if_cd_ready=0, click_f=False)
                if self._switch_if_full():
                    return
                mode = self._refresh_mode()
            full = self.is_e_forte_full()
            if (full and time.monotonic() - self.last_skill >= self.MIN_SKILL_INTERVAL
                    and self.resonance_available()):
                if self._use_enhanced_skill():
                    return
                continue
            # 노란불에서 회로가 덜 찼으면 일반 E/질주 대신 교체를 시도한다.
            # 교체가 불가능하면 원거리 평타로 충전하여 멈추지 않는다.
            if mode == 'yellow' and not full:
                if self._try_quick('노란불 체류 단축'):
                    return
            # 빨간불은 회로를 우선 충전. 정해진 시간에 충전되지 않으면
            # 파티 전체 체류 시간을 줄이기 위해 일반 교체를 고려한다.
            elif (mode == 'red' and not full
                    and time.monotonic() - start >= self.MELEE_SLICE):
                if self._try_quick('근거리 체류 제한'):
                    return
            if self._attack(self.ATTACK_BLOCK):
                return
        if self._switch_if_full():
            return
        if self.echo_available():
            self.click_echo(time_out=0)
            if self._switch_if_full():
                return
        self._finish()
