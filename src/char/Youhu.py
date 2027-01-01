import time

from src.char.BaseChar import BaseChar


class Youhu(BaseChar):
    # 유호 v9: v8 기물 선택 유지, 감정 완료 뒤 제한적 퀵스왑
    FIELD_TIME_OUT = 12.0
    ATTACK_INTERVAL = 0.10
    ATTACK_BLOCK = 0.30
    INTRO_ATTACK_TIME = 0.85
    FIRST_ATTACK_TIME = 0.25
    APPRAISAL_TIME = 0.95
    HEAVY_HOLD = 0.60
    HEAVY_RETRY_INTERVAL = 1.8
    FROST_FALLBACK_TIME = 3.2
    FROST_CHARGE_HOLD = 1.2
    SKILL_RETRY_INTERVAL = 1.5

    # 기물 선택/감정은 보호하고 스킬 대기 구간에서만 교체한다.
    QUICKSWAP_ENABLED = True
    QUICK_FIELD_TIME = 3.2
    QUICK_CON_LIMIT = 0.75
    MIN_QUICK_INTERVAL = 4.0
    MIN_FIELD_FOR_SWAP = 1.1

    # R 입력을 기준으로 선택 키를 반복한다.
    SELECT_KEY = 'w'
    SELECT_START_DELAY = 0.25
    SELECT_INTERVAL = 0.20
    SELECT_KEY_HOLD = 0.10
    CAST_CONFIRM_TIMEOUT = 1.25
    VISIBLE_SELECT_DELAY = 1.05
    CD_CONFIRM_MIN = 1.0
    CD_CONFIRM_FRAMES = 2
    LIBERATION_KEY_HOLD = 0.10
    LIBERATION_TIMEOUT = 7.0

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._last_skill = float('-inf')
        self._last_heavy = float('-inf')
        self._first_rotation = True
        self._last_quick = float('-inf')
        self._quick_used = False

    def reset_state(self):
        super().reset_state()
        self._last_skill = float('-inf')
        self._last_heavy = float('-inf')
        self._first_rotation = True
        self._last_quick = float('-inf')
        self._quick_used = False

    def _attack(self, duration, stop_on_con=True):
        self.check_combat()
        self.continues_normal_attack(
            duration, interval=self.ATTACK_INTERVAL,
            until_con_full=stop_on_con)
        self.task.next_frame()

    def _appraise(self, duration=None):
        # 획득한 기물을 먼저 감정한다. 길조 개수는 추정하지 않는다.
        self._attack(self.APPRAISAL_TIME if duration is None else duration,
                     stop_on_con=False)

    def _finish(self):
        self.check_combat()
        if self.echo_available():
            self.click_echo(time_out=0)
        self.switch_next_char()
        if not self.is_current_char:
            self._quick_used = False

    def _switch_if_full(self):
        if self.is_con_full():
            self.logger.debug('유호 v9: 협주 완료, 에코 후 교체')
            self._finish()
            return True
        return False

    def _try_quick(self, field_start):
        # 호출 지점은 R 선택 및 기물 감정이 끝난 일반 전투 루프뿐이다.
        # 길조 개수와 감정 성공 여부를 협주 증가량으로 추정하지 않는다.
        if (not self.QUICKSWAP_ENABLED or self._quick_used
                or self.task.in_liberation or not self.is_current_char
                or self.has_sub_dps_intro):
            return False
        now = time.monotonic()
        if (now - field_start < self.QUICK_FIELD_TIME
                or now - self._last_quick < self.MIN_QUICK_INTERVAL
                or self.time_elapsed_accounting_for_freeze(self.last_perform)
                < self.MIN_FIELD_FOR_SWAP):
            return False
        self.check_combat()
        self.task.next_frame()
        if self._switch_if_full():
            return True
        if self.get_current_con() >= self.QUICK_CON_LIMIT:
            return False
        # 사용할 수 있는 스킬/회로가 남아 있으면 충전을 먼저 진행한다.
        if (self.resonance_available() or self.is_mouse_forte_full()
                or self.is_forte_full()):
            return False
        if self.task.use_liberation and self.liberation_available():
            return False
        # 기존 선택기를 사용하여 캐릭터/버프/힐러 제한을 보존한다.
        target = self.task._choose_switch_target(self, False)
        if (not target or target == self
                or self.task._target_has_switch_cd(target)
                or target.healer_full_con_switch_locked() or target.wait_switch()):
            return False
        self._last_quick = time.monotonic()
        self.logger.info(f'유호 v9: 스킬 대기 구간 퀵스왑, 후보={target}')
        self.switch_next_char()
        if not self.is_current_char:
            # 협주를 채우기 전 반복 교체로 힐러가 기물을 못 모으는 것을 방지.
            self._quick_used = True
            return True
        return False

    def _heavy(self, hold):
        self.check_combat()
        self._last_heavy = time.monotonic()
        # 예외가 발생하더라도 마우스 버튼을 반드시 해제한다.
        self.task.mouse_down()
        try:
            self.sleep(hold)
        finally:
            self.task.mouse_up()
        self.task.next_frame()
        self._appraise()

    def _use_skill_and_appraise(self):
        self._last_skill = time.monotonic()
        self.logger.debug('유호 v9: E 후 기물 감정')
        self.send_resonance_key()
        self.record_resonance_use()
        self._appraise()

    def _opening_without_intro(self):
        # 처음부터 필드에 있으면 변주로 기물을 받지 못한다.
        # 현재 화면을 갱신하고 E로 기물을 얻은 뒤 바로 감정한다.
        self.check_combat()
        self.task.next_frame()
        self.logger.info('유호 v9: 변주 없는 최초 진입 처리')
        if self.resonance_available():
            self._use_skill_and_appraise()
        else:
            # E를 당장 쓸 수 없다면 정지하지 않고 평타로 시작한다.
            self._attack(self.FIRST_ATTACK_TIME)
            if not self.is_con_full() and self.resonance_available():
                self._use_skill_and_appraise()

    def do_perform(self):
        self.logger.debug('유호 v9: 전투 시작')
        liberation_attempted = False
        field_start = time.monotonic()
        deadline = field_start + self.FIELD_TIME_OUT

        # 시간 기준만으로 첫 진입을 판단하면 인식 지연 시 놓칠 수 있다.
        # 팀 초기화 이후 첫 실행 플래그도 함께 사용한다.
        first_engage = self._first_rotation or self.is_first_engage()
        self._first_rotation = False
        self.check_combat()
        self.task.next_frame()
        if self._switch_if_full():
            return
        if self.has_intro:
            self._appraise(self.INTRO_ATTACK_TIME)
        elif first_engage:
            self._opening_without_intro()
        if self._switch_if_full():
            return

        last_action = time.monotonic()
        while time.monotonic() < deadline:
            self.check_combat()
            self.task.next_frame()
            if self._switch_if_full():
                return

            now = time.monotonic()

            # 공명 해방 우선. 선택과 감정이 끝나기 전에는 교체하지 않는다.
            if (not liberation_attempted and self.task.use_liberation
                    and self.liberation_available()):
                liberation_attempted = True
                if self.click_liberation():
                    self.logger.info('유호 v9: 해방 후 평타 감정 시작')
                    self._appraise()
                else:
                    self.logger.info('유호 v9: 해방 미확인, 즉시 일반 공격 복귀')
                    self._attack(self.ATTACK_BLOCK)
                last_action = time.monotonic()
                continue

            # 공명 회로 / 강화 강공격 표시가 있을 때만 우선 소비한다.
            # 서리빛과 길조 4개는 공통 검출기로 구분할 수 없다.
            if (now - self._last_heavy >= self.HEAVY_RETRY_INTERVAL
                    and self.is_mouse_forte_full()):
                self.logger.debug('유호 v9: 강화 강공격 시도')
                self._heavy(self.HEAVY_HOLD)
                last_action = time.monotonic()
                continue

            if (now - self._last_skill >= self.SKILL_RETRY_INTERVAL
                    and self.resonance_available()):
                self._use_skill_and_appraise()
                last_action = time.monotonic()
                continue

            if (now - self._last_heavy >= self.HEAVY_RETRY_INTERVAL
                    and self.is_forte_full()):
                self._heavy(self.HEAVY_HOLD)
                last_action = time.monotonic()
                continue

            # 감정 뒤 스킬이 비는 구간에만 퀵스왑. 준비된 행동을 자르지 않는다.
            if self._try_quick(field_start):
                return

            # 일반 공격으로 서리빛을 채우되, 오랫동안 회로가
            # 인식되지 않으면 차징 강공격을 제한적으로 사용한다.
            if (now - last_action >= self.FROST_FALLBACK_TIME
                    and now - self._last_heavy >= self.HEAVY_RETRY_INTERVAL):
                self.logger.debug('유호 v9: 서리빛 차징 시도')
                self._heavy(self.FROST_CHARGE_HOLD)
                last_action = time.monotonic()
                continue

            self._attack(self.ATTACK_BLOCK)

        self.logger.debug('유호 v9: 체류 시간 제한, 교체')
        self._finish()

    def click_liberation(self, con_less_than=-1, send_click=True,
                         wait_if_cd_ready=0, animation_min_duration=0,
                         click_f=False):
        # 실제 해방 근거가 없는 상태에서는 이동키를 보내지 않는다.
        if not self.task.use_liberation or self.task.in_liberation:
            return False
        if con_less_than > 0 and self.get_current_con() > con_less_than:
            return False

        self.check_combat()
        self.task.next_frame()
        in_team, current_index, _ = self.task.in_team()
        if not in_team or current_index != self.index:
            return False
        if not self.liberation_available() or self.has_cd('liberation'):
            return False

        old_flag = self.task.in_liberation
        hidden_wall = None
        hidden_end_wall = None
        seen_hidden = False
        hidden_select_count = 0
        select_count = 0
        cd_frames = 0
        cd_confirmed = False
        returned = False
        same_char = True
        start = time.monotonic()
        next_select = start + self.SELECT_START_DELAY
        self.logger.info('유호 v9: R 입력, 실제 발동 확인 시작')

        def select_once():
            # 누른 키를 예외가 발생하더라도 항상 해제한다.
            try:
                self.task.send_key(self.SELECT_KEY,
                                   down_time=self.SELECT_KEY_HOLD)
            finally:
                self.task.send_key_up(self.SELECT_KEY)

        try:
            self.send_liberation_key(down_time=self.LIBERATION_KEY_HOLD)
            while time.monotonic() - start < self.LIBERATION_TIMEOUT:
                self.task.next_frame()
                now = time.monotonic()
                elapsed = now - start
                in_team, current_index, _ = self.task.in_team()
                if in_team and current_index != self.index:
                    same_char = False
                    break

                if not in_team:
                    if not seen_hidden:
                        hidden_wall = time.time()
                        seen_hidden = True
                    self.task.in_liberation = True
                    if now >= next_select:
                        select_count += 1
                        hidden_select_count += 1
                        select_once()
                        self.logger.debug(
                            f'유호 v9: HUD 숨김 상태 W 선택 {select_count}회')
                        next_select = time.monotonic() + self.SELECT_INTERVAL
                else:
                    self.task.in_liberation = old_flag
                    if seen_hidden and hidden_end_wall is None:
                        hidden_end_wall = time.time()
                    # 숨겨진 HUD에서 이미 선택했다면 복귀 이후 W 금지.
                    if seen_hidden and hidden_select_count > 0:
                        returned = True
                        break

                    # HUD가 계속 표시되는 경우: R 전에는 쿨타임이 없었고,
                    # 입력 후 두 프레임 연속 실제 쿨타임 수치가 검출되어야 한다.
                    if not cd_confirmed:
                        cd = self.task.get_cd('liberation')
                        cd_frames = cd_frames + 1 if cd > self.CD_CONFIRM_MIN else 0
                        cd_confirmed = cd_frames >= self.CD_CONFIRM_FRAMES

                    # HUD 인식 누락에 대비한 선택은 발동 근거가 있을 때
                    # 단 한 번만 허용한다. 일반 이동 중 반복 W는 금지한다.
                    if cd_confirmed and elapsed >= self.VISIBLE_SELECT_DELAY:
                        select_count += 1
                        select_once()
                        self.logger.info('유호 v9: 쿨타임 확인 후 W 단발 선택')
                        returned = True
                        break

                    if elapsed >= self.CAST_CONFIRM_TIMEOUT:
                        returned = True
                        if not cd_confirmed and not seen_hidden:
                            self.logger.info('유호 v9: R 발동 미확인, W 입력 생략')
                        break

                self.sleep(0.04, check_combat=False)
        finally:
            try:
                self.task.send_key_up(self.SELECT_KEY)
            finally:
                self.task.in_liberation = old_flag
                if hidden_wall is not None:
                    end = hidden_end_wall if hidden_end_wall is not None else time.time()
                    self.add_freeze_duration(hidden_wall, end - hidden_wall)

        confirmed = same_char and (cd_confirmed or seen_hidden)
        self.logger.info(
            f'유호 v9: W {select_count}회, HUD 복귀={returned}, '
            f'쿨타임 확인={cd_confirmed}, 해방 추정={confirmed}')
        if not same_char:
            self.task.raise_not_in_combat('Youhu unexpected character change')
        if not returned and seen_hidden:
            self.task.raise_not_in_combat('Youhu liberation animation timeout')
        if confirmed:
            self.record_liberation_use()
            self._liberation_available = False
        return confirmed
