import time

import cv2
import numpy as np

from src.char.BaseChar import BaseChar, SwitchPriority


class Rebecca(BaseChar):
    """풀돌 기준 v10: v8 공격 보존, 범용 동적 교체 우선순위."""

    QUICKSWAP_ENABLED = True
    FIELD_TIME_OUT = 6.5
    ATTACK_INTERVAL = 0.10
    ATTACK_BLOCK = 0.15
    SKILL_HOLD = 0.10
    SKILL_SETTLE = 0.30
    SKILL_RETRY_INTERVAL = 0.85
    SKILL_FAILED_RETRY = 0.55
    HEAVY_HOLD = 1.50
    HEAVY_CONFIRM = 0.85
    HEAVY_RETRY_INTERVAL = 0.65
    LIB_ENTER_TIMEOUT = 1.25
    LIB_HOLD = 0.10
    LIB_MAX_TIME = 10.2
    LIB_MIN_HUD_RETURN = 4.5
    LIB_FINISH_ATTACK = 0.45
    QUICKSWAP_MIN_TIME = 1.15
    QUICKSWAP_CON_LIMIT = 0.75

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.check_f_on_switch = False
        self._intro_seen = False

    def reset_state(self):
        super().reset_state()
        self._intro_seen = False

    def get_switch_priority(self, current_char=None, has_intro=False,
                            target_low_con=False):
        base = super().get_switch_priority(current_char, has_intro, target_low_con)
        return self._burst_switch_priority(base, current_char, has_intro, target_low_con)

    def _burst_switch_priority(self, base, current_char, has_intro, target_low_con):
        # 반주 배분, 긴급 교체, 기존 복귀 우선순위는 그대로 보존한다.
        if (base != SwitchPriority.NORMAL or has_intro or target_low_con
                or current_char is None or current_char is self
                or self.is_current_char or not self.task.use_liberation
                or not self._liberation_available
                or self.task._target_has_switch_cd(self)):
            return base
        # 힐러가 아직 버프를 제공하지 못했고 한동안 등장하지 않았다면
        # 공통 선택기가 기존 지원 우선순위를 적용할 수 있게 한다.
        for char in self.task.chars:
            if (char is not None and char is not current_char and char.is_healer
                    and not char.has_buff() and not char.healer_full_con_switch_locked()
                    and not self.task._target_has_switch_cd(char)
                    and self.time_elapsed_accounting_for_freeze(char.last_switch_in_time) >= 10.0):
                return base
        return SwitchPriority.HIGH + 5

    def _ready_teammate_for_handoff(self):
        # 강제 대상 지정 없이 공통 선택기가 실제로 고른 대상만 확인한다.
        if (not self.task.use_liberation or self.task.in_liberation
                or not self.is_current_char or self.has_sub_dps_intro
                or self.time_elapsed_accounting_for_freeze(self.last_perform) < 2.5
                or self._r_ready() or self.get_current_con() >= 0.75
                or self.resonance_available()):
            return False
        visible, index, _ = self.task.in_team()
        if not visible or index != self.index:
            return False
        self.task.update_lib_portrait_icon()
        target = self.task._choose_switch_target(self, False)
        if (target is None or target is self or target.is_healer
                or not (target.is_main_dps or target.is_sub_dps)
                or not target._liberation_available
                or target.healer_full_con_switch_locked()
                or self.task._target_has_switch_cd(target) or target.wait_switch()):
            return False
        self.logger.info(f'{self}: 핵심 기술 대기 중 해방 준비 대상에게 교체 ({target})')
        return True

    def _attack(self, duration):
        self.check_combat()
        self.continues_normal_attack(duration, interval=self.ATTACK_INTERVAL)
        self.task.next_frame()

    def _r_ready(self):
        return bool(self.task.use_liberation and self.liberation_available())

    def _can_quickswap(self):
        if not self.QUICKSWAP_ENABLED or not self._intro_seen:
            return False
        if self.time_elapsed_accounting_for_freeze(self.last_perform) < self.QUICKSWAP_MIN_TIME:
            return False
        if self.get_current_con() >= self.QUICKSWAP_CON_LIMIT or self._r_ready():
            return False
        for char in self.task.chars:
            if char is None or char == self:
                continue
            if char.healer_full_con_switch_locked():
                continue
            if self.task._target_has_switch_cd(char):
                continue
            if char.get_switch_priority(current_char=self, has_intro=False,
                                        target_low_con=False) > SwitchPriority.NO:
                return True
        return False

    @staticmethod
    def _rebecca_forte_ready(frame):
        # 실제 1920x1080 스크린샷의 하단 중앙 HUD 기준.
        # 보라색 Fervor 회로 + 노란 좌클릭 표시 + 흰색 마우스 외곽을 함께 확인.
        if frame is None or frame.ndim != 3 or frame.shape[2] < 3:
            return False
        h, w = frame.shape[:2]
        scale = h / 1080.0
        x1 = round(w / 2 + (900 - 960) * scale)
        x2 = round(w / 2 + (1170 - 960) * scale)
        y1, y2 = round(980 * scale), round(1015 * scale)
        if x1 < 0 or x2 > w or y1 < 0 or y2 > h or x2 <= x1 or y2 <= y1:
            return False
        roi = cv2.resize(frame[y1:y2, x1:x2, :3], (270, 35),
                         interpolation=cv2.INTER_LINEAR)
        hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

        def region(xa, ya, xb, yb):
            return hsv[ya-980:yb-980, xa-900:xb-900]

        def purple(a):
            return np.mean((a[:, :, 0] >= 120) & (a[:, :, 0] <= 165)
                           & (a[:, :, 1] >= 40) & (a[:, :, 2] >= 145))

        def white(a):
            return np.mean((a[:, :, 1] < 75) & (a[:, :, 2] >= 180))

        a = region(1133, 990, 1145, 1004)
        yellow = ((a[:, :, 0] >= 18) & (a[:, :, 0] <= 40)
                  & (a[:, :, 1] >= 90) & (a[:, :, 2] >= 150))
        if np.mean(yellow) < 0.09:
            return False
        if white(region(1129, 987, 1159, 1012)) < 0.14:
            return False
        if white(region(1118, 989, 1128, 1007)) < 0.055:
            return False
        return (purple(region(910, 989, 947, 1005)) >= 0.40
                and purple(region(985, 989, 1030, 1005)) >= 0.40
                and purple(region(1063, 989, 1105, 1005)) >= 0.28)

    def _specific_forte(self):
        in_team, index, _ = self.task.in_team()
        if not in_team or index != self.index:
            return False
        return self._rebecca_forte_ready(self.task.frame)

    def _forte_source(self):
        if self._specific_forte():
            return 'rebecca_hud'
        # 아직 캡처하지 못한 모드의 기존 감지는 보존한다.
        if self.is_mouse_forte_full():
            return 'mouse'
        if self.is_forte_full():
            return 'bar'
        return None

    def _enhanced_heavy(self, source=None):
        source = source or self._forte_source()
        if not source:
            return False
        self.check_combat()
        self.logger.info(f'레베카 v7: 강화 강공격 시도 (감지={source})')
        # 헌트리스의 길게 누르고 놓기 및 거츠의 길게 누르기를 모두 고려.
        # 누르는 도중 회로가 실제로 사라지면 조기에 놓아 불필요한 소모를 줄인다.
        detector = {'rebecca_hud': self._specific_forte,
                    'mouse': self.is_mouse_forte_full,
                    'bar': self.is_forte_full}[source]
        start = time.monotonic()
        empty_frames = 0
        try:
            self.task.mouse_down()
            while time.monotonic() - start < self.HEAVY_HOLD:
                self.sleep(0.10)
                self.task.next_frame()
                if not self.task.in_team()[0]:
                    break
                if not detector():
                    empty_frames += 1
                    if (source != 'rebecca_hud' and empty_frames >= 2
                            and time.monotonic() - start >= 0.45):
                        break
                else:
                    empty_frames = 0
        finally:
            self.task.mouse_up()
        # 확인 구간에는 평타, E, R을 보내지 않는다.
        start = time.monotonic()
        empty_frames = 0
        while time.monotonic() - start < self.HEAVY_CONFIRM:
            self.check_combat()
            self.sleep(0.10)
            self.task.next_frame()
            if not self.task.in_team()[0]:
                empty_frames = 0
                continue
            if not detector():
                empty_frames += 1
                if empty_frames >= 2:
                    self.sleep(0.25)
                    self.logger.info(f'레베카 v7: 회로 소비 추정 (감지={source})')
                    return True
            else:
                empty_frames = 0
        self.logger.info(f'레베카 v7: 강화 강공격 소비 미확인 (감지={source})')
        return False

    def _echo(self):
        if self.echo_available():
            self.click_echo(time_out=0)
            self._attack(0.20)

    def _finish_after_liberation(self):
        self.task.next_frame()
        if self.task.in_team()[0]:
            source = self._forte_source()
            if source:
                self._enhanced_heavy(source)
            self._echo()
            if not self.is_con_full() and not self._forte_source():
                self._attack(0.45)
            return self.switch_next_char()

    def do_perform(self):
        self.logger.debug('레베카: 전투 시작 v10')
        start = time.monotonic()
        next_heavy_at = float('-inf')
        next_skill_at = float('-inf')
        entry_probe_pending = True
        lib_attempted = False
        heavy_consumed = False
        heavy_failures = 0
        skill_attempts = 0
        if self.has_intro:
            self._intro_seen = True

        while time.monotonic() - start < self.FIELD_TIME_OUT:
            self.check_combat()
            self.task.next_frame()
            if not self.task.in_team()[0]:
                self.sleep(0.05, check_combat=False)
                continue
            now = time.monotonic()
            source = self._forte_source()
            if not source:
                heavy_failures = 0
            # 충전 완료라면 먼저 강공격을 소비. 실패 시 R/E까지 굶기지 않는다.
            if source and heavy_failures < 2 and now >= next_heavy_at:
                ok = self._enhanced_heavy(source)
                next_heavy_at = time.monotonic() + self.HEAVY_RETRY_INTERVAL
                if ok:
                    heavy_consumed = True
                    heavy_failures = 0
                else:
                    heavy_failures += 1
                self.task.next_frame()
                if not self.task.in_team()[0]:
                    continue
                source = self._forte_source()
                now = time.monotonic()

            if source == 'rebecca_hud' and heavy_failures < 2:
                self.sleep(0.05)
                continue

            if not lib_attempted and self._r_ready():
                lib_attempted = True
                if self.perform_hmg_mode():
                    return self._finish_after_liberation()
                self.task.next_frame()
                if not self.task.in_team()[0]:
                    continue
                now = time.monotonic()
                source = self._forte_source()

            # 정상적인 회로 소비 시 반주/퀵스왑. 충전 표시가 남으면 먼저 재시도.
            if not source and not self._r_ready():
                if self.is_con_full():
                    self._echo()
                    return self.switch_next_char()
                if heavy_consumed and self._can_quickswap():
                    self._echo()
                    return self.switch_next_char()

            e_ready = self.resonance_available()
            probe = entry_probe_pending
            entry_probe_pending = False
            if now >= next_skill_at and (e_ready or probe):
                skill_attempts += 1
                self.logger.debug(f'레베카: E 입력 {skill_attempts}회차')
                self.send_resonance_key(interval=0.0, down_time=self.SKILL_HOLD)
                self.sleep(self.SKILL_SETTLE)
                self.task.next_frame()
                cd_seen = self.has_cd('resonance')
                if cd_seen and e_ready:
                    self.record_resonance_use()
                next_skill_at = time.monotonic() + (
                    self.SKILL_RETRY_INTERVAL if cd_seen else self.SKILL_FAILED_RETRY)
                continue

            # 재시도할 수 있는 충전 상태에서는 평타로 덮어쓰지 않는다.
            if source and heavy_failures < 2:
                self.sleep(0.05)
                continue
            if source == 'rebecca_hud':
                # 두 번 실패하면 E/R은 허용하되 충전 표시가 남은 채 평타를 난사하지 않는다.
                self.sleep(0.10)
                continue
            # 회로 충전 표시가 없는 일반 공격 구간에만 추가 교체 허용.
            if not source and self._ready_teammate_for_handoff():
                self._echo()
                return self.switch_next_char()
            self._attack(self.ATTACK_BLOCK)

        self.task.next_frame()
        if not self.task.in_team()[0]:
            return
        source = self._forte_source()
        if source and heavy_failures < 2 and time.monotonic() >= next_heavy_at:
            self._enhanced_heavy(source)
        if not lib_attempted and self._r_ready():
            if self.perform_hmg_mode():
                return self._finish_after_liberation()
        self.task.next_frame()
        if self.task.in_team()[0]:
            self._echo()
            return self.switch_next_char()

    def perform_hmg_mode(self):
        if not self._r_ready() or self.task.in_liberation:
            return False
        self.check_combat()
        self.logger.debug('레베카: 기관총 해방 시도')
        start = time.monotonic()
        confirmed = False
        saw_hidden_hud = False
        previous_flag = self.task.in_liberation
        try:
            # R 길게 누르기는 조기 폭발을 유발하므로 짧게 한 번만 입력한다.
            self.send_liberation_key(down_time=self.LIB_HOLD)
            while time.monotonic() - start < self.LIB_ENTER_TIMEOUT:
                self.task.next_frame()
                visible = self.task.in_team()[0]
                if not visible:
                    saw_hidden_hud = True
                    confirmed = True
                    self.task.in_liberation = True
                    break
                if self.has_cd('liberation'):
                    confirmed = True
                    break
                self.click(interval=self.ATTACK_INTERVAL)
                self.sleep(0.05)
            if not confirmed:
                self.logger.debug('레베카: 해방 발동 미확인, 일반 전투 복귀')
                return False
            self.record_liberation_use()
            self._liberation_available = False
            hmg_start = time.monotonic()
            visible_frames = 0
            hidden_start = hmg_start if saw_hidden_hud else None
            # 스킬 설명상 평타 유지로도 화력 강화 가능. v7의 반복 클릭만 교체.
            # HUD 복귀는 여전히 간접 지표이며 과부하 자체를 인식하지는 않는다.
            end_reason = '시간 제한'
            try:
                self.task.mouse_down()
                while time.monotonic() - hmg_start < self.LIB_MAX_TIME:
                    self.task.next_frame()
                    visible = self.task.in_team()[0]
                    if not visible:
                        if hidden_start is None:
                            hidden_start = time.monotonic()
                        saw_hidden_hud = True
                        visible_frames = 0
                        self.task.in_liberation = True
                    else:
                        visible_frames += 1
                        self.task.in_liberation = False
                        if (saw_hidden_hud and hidden_start is not None
                                and time.monotonic() - hidden_start >= self.LIB_MIN_HUD_RETURN
                                and visible_frames >= 3):
                            end_reason = 'HUD 복귀'
                            break
                    self.sleep(0.06, check_combat=visible)
            finally:
                self.task.mouse_up()
            self.logger.info(f'레베카 v8: 기관총 좌클릭 유지 '
                             f'{time.monotonic() - hmg_start:.2f}초, 종료={end_reason}')
            self.logger.debug('레베카: 기관총 보호 구간 종료')
        finally:
            self.task.in_liberation = previous_flag
        # HUD가 아직 숨겨져 있으면 캐릭터 교체를 강행하지 않는다.
        self.task.next_frame()
        if not self.task.in_team()[0]:
            self.task.wait_in_team_and_world(time_out=2, raise_if_not_found=False)
            self.task.next_frame()
            if not self.task.in_team()[0]:
                self.check_combat()
                return False
        self._attack(self.LIB_FINISH_ATTACK)
        return True
