import time

from src.char.BaseChar import BaseChar, SwitchPriority


class Calcharo(BaseChar):
    # 일반 상태에서는 자애 스왑 캔슬, 해방 상태에서는 단독 전투
    ATTACK_INTERVAL = 0.10
    SKILL_FOLLOW = 0.65
    HEAVY_HOLD = 0.60
    MERCY_CONFIRM = 0.25
    NORMAL_TIME = 2.0
    LIBERATION_TIME = 11.0
    LIBERATION_FINISH = 0.50
    RETURN_WINDOW = 3.0
    # 실전 조정값: 평타 2단 대시 캔슬은 화면에서 단계 확인 불가
    DASH_CANCEL_ENABLED = True
    BASIC1_TIME = 0.30
    BASIC2_TIME = 0.38
    DASH_RECOVERY = 0.16
    MESSENGER_PROTECT = 1.10
    DASH_LIMIT = 2
    BURST_HARD_LIMIT = 13.0
    QUICKSWAP_ENABLED = True

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._clear_rotation()

    def _clear_rotation(self):
        self._return_until = 0.0
        self._mercy_time = -1.0
        self._liberation_active = False

    def reset_state(self):
        super().reset_state()
        self._clear_rotation()

    def get_switch_priority(self, current_char=None, has_intro=False,
                            target_low_con=False):
        # 대기 중에는 자신의 해방 준비 여부만 사용한다.
        # 반주 교체 및 다른 캐릭터의 MUST 우선순위는 침범하지 않는다.
        if (self.QUICKSWAP_ENABLED and not has_intro
                and self.task.use_liberation
                and self._liberation_available
                and time.monotonic() < self._return_until
                and self.time_elapsed_accounting_for_freeze(self.last_switch_time) > 1.0):
            return SwitchPriority.HIGH + 10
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

    def _forte_full(self):
        return bool(self.is_mouse_forte_full() or self.is_forte_full())

    def _r_ready(self):
        return bool(self.task.use_liberation and self.liberation_available())

    def _quick_target(self):
        if not self.QUICKSWAP_ENABLED or self._liberation_active:
            return None
        if self.has_sub_dps_intro or self.is_con_full():
            return None
        if self.time_elapsed_accounting_for_freeze(self.last_perform) <= 1.05:
            return None
        # 기존 선택기를 그대로 사용하고 교체 불가 대상은 피한다.
        target = self.task._choose_switch_target(self, False)
        if not target or target == self or self.task._target_has_switch_cd(target):
            return None
        if target.healer_full_con_switch_locked() or target.wait_switch():
            return None
        return target

    def _mercy(self):
        if not self._forte_full():
            return False
        self.logger.debug('카카루: 자애 시도')
        self.heavy_attack(duration=self.HEAVY_HOLD)
        # 회로가 실제로 소비됐는지 짧게 확인하고 후딜을 교체로 줄인다.
        deadline = time.monotonic() + self.MERCY_CONFIRM
        self.task.next_frame()
        while self._forte_full() and time.monotonic() < deadline:
            self.check_combat()
            self.sleep(0.05)
            self.task.next_frame()
        if self._forte_full():
            self._attack(0.45)
            return False
        self._mercy_time = time.monotonic()
        target = self._quick_target()
        # 이미 해방이 준비됐다면 자애 버프를 유지하며 바로 해방.
        if target and not self._r_ready():
            self._return_until = time.monotonic() + self.RETURN_WINDOW
            self.logger.debug('카카루: 자애 퀵스왑')
            self.switch_next_char()
            if not self.is_current_char:
                return True
            self._return_until = 0.0
        self._attack(0.45)
        return False

    def _build_forte(self):
        for _ in range(3):
            self.check_combat()
            if self._forte_full() or not self.resonance_available():
                break
            self.send_resonance_key()
            self.record_resonance_use()
            self._attack(self.SKILL_FOLLOW)

    def _burst_rotation(self):
        # 해방 애니메이션 종료 후 11초. 화면상 가득 찬 회로의
        # 소비만 기록하며 실제 명중/개별 살의 스택은 추정하지 않는다.
        start = time.time()
        hard_end = time.monotonic() + self.BURST_HARD_LIMIT
        next_input = 0.0
        protect_until = 0.0
        full_seen = False
        empty_frames = 0
        messenger_candidates = 0
        full_since = 0.0
        phase = 0
        dash_count = 0
        while (self.time_elapsed_accounting_for_freeze(start) < self.LIBERATION_TIME
               and time.monotonic() < hard_end):
            self.check_combat()
            self.task.next_frame()
            now = time.monotonic()
            remaining = self.LIBERATION_TIME - self.time_elapsed_accounting_for_freeze(start)
            if not self.task.in_team()[0]:
                # HUD가 사라지면 회로 감소로 세지 않는다.
                empty_frames = 0
                self.sleep(0.05)
                continue
            full = self._forte_full()
            if full:
                if not full_seen:
                    full_since = now
                full_seen = True
                empty_frames = 0
                # 회로가 가득 찼다면 대시보다 사형 선고가 우선.
                if now >= next_input or phase != 0:
                    self.click()
                    next_input = now + self.ATTACK_INTERVAL
                    phase = 0
                else:
                    self.sleep(min(0.05, max(0.0, next_input - now)))
                continue
            if full_seen:
                empty_frames += 1
                if empty_frames >= 2:
                    full_seen = False
                    empty_frames = 0
                    # 해방 종료 직전 HUD 변경은 발동으로 오인할 수 있다.
                    if remaining > 0.25 and now - full_since < 2.5:
                        messenger_candidates += 1
                        protect_until = now + self.MESSENGER_PROTECT
                        self.logger.info(f'카카루: 사형 선고 회로 소비 추정 {messenger_candidates}회')
                    phase = 0
                    dash_count = 0
                    next_input = 0.0
                else:
                    self.sleep(0.05)
                    continue
            if now < next_input:
                self.sleep(min(0.05, next_input - now))
                continue
            # 사형 선고 모션 보호 중 및 마지막 1.3초에는 대시 금지.
            can_dash = (self.DASH_CANCEL_ENABLED and messenger_candidates > 0
                        and dash_count < self.DASH_LIMIT and now >= protect_until
                        and remaining > 1.3)
            if not can_dash:
                self.click()
                phase = 0
                next_input = now + self.ATTACK_INTERVAL
            elif phase == 0:
                self.click()
                phase = 1
                next_input = now + self.BASIC1_TIME
            elif phase == 1:
                self.click()
                phase = 2
                next_input = now + self.BASIC2_TIME
            else:
                # 평타 2단 명중은 확인할 수 없어 최대 두 번만 시도.
                self.task.click(key='right', down_time=0.05)
                dash_count += 1
                phase = 0
                next_input = now + self.DASH_RECOVERY
        self.logger.info(f'카카루: 해방 종료, 사형 선고 회로 소비 추정 {messenger_candidates}회')
        # 마지막 회로 소비 직후에만 마무리 입력을 허용한다.
        finish = min(self.LIBERATION_FINISH, max(0.0, protect_until - time.monotonic()))
        if finish > 0:
            self._attack(finish)

    def _liberate(self):
        if not self._r_ready():
            return False
        # 공통 함수 안에서 첫 사형 선고가 먼저 입력되는 것을 방지.
        if not self.click_liberation(send_click=False, wait_if_cd_ready=0, click_f=False):
            return False
        self._return_until = 0.0
        self._liberation_active = True
        self.logger.debug('카카루: 해방 유지 v6, 교체 금지')
        try:
            self._burst_rotation()
        finally:
            self._liberation_active = False
            self._mercy_time = -1.0
        self.switch_next_char()
        return True

    def do_perform(self):
        self._return_until = 0.0
        if self.has_intro:
            self._attack(0.8)
        # 자애 직후 복귀했다면 이미 얻은 버프를 활용해 해방을 앞당긴다.
        recent_mercy = 0 <= time.monotonic() - self._mercy_time < 4.0
        if not (recent_mercy and self._r_ready()):
            self._build_forte()
            if self._mercy():
                return
        if self.echo_available():
            if self.click_echo(time_out=0):
                self._attack(0.3)
        if self._liberate():
            return
        # 해방 실패 시 같은 방문에서 R을 연타하지 않는다.
        r_attempted = self._r_ready()
        deadline = time.monotonic() + self.NORMAL_TIME
        while time.monotonic() < deadline:
            if self.is_con_full():
                break
            # 해방/자애가 준비된 경우에는 기존 공격 사이클을 유지한다.
            if not self._forte_full() and self._ready_teammate_for_handoff():
                break
            self._attack(0.30)
            if not r_attempted and self._r_ready():
                r_attempted = True
                if self._liberate():
                    return
        self.switch_next_char()
