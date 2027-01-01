import time

from src.char.BaseChar import BaseChar


class Lingyang(BaseChar):
    """능양 v2: 6돌 평타/E 교대 사자춤 사이클."""

    GROUND_TIME_OUT = 5.0
    GROUND_ATTACK_BLOCK = 0.25
    GROUND_SKILL_INTERVAL = 0.9
    INPUT_HOLD = 0.10
    ATTACK_INTERVAL = 0.10
    HEAVY_HOLD = 0.55
    ENTRY_TIMEOUT = 1.0
    LIBERATION_BUFF_TIME = 14.0
    LION_DURATION = 5.0
    BUFFED_LION_DURATION = 10.0
    LION_BASIC_TIME = 0.70
    LION_SKILL_TIME = 0.78
    FINISH_WINDOW = 1.0
    FINISH_FOLLOW = 0.8

    def _attack(self, duration):
        self.continues_normal_attack(duration, interval=self.ATTACK_INTERVAL)
        self.task.next_frame()

    def _full(self):
        return bool(self.is_mouse_forte_full() or self.is_forte_full())

    def _basic(self):
        # BaseChar.click은 down_time을 0.01로 고정하므로 task 사용.
        self.task.click(down_time=self.INPUT_HOLD)

    def _buff_left(self):
        if self.last_liberation <= 0:
            return 0.0
        return max(0.0, self.LIBERATION_BUFF_TIME -
                   self.time_elapsed_accounting_for_freeze(self.last_liberation))

    def _enter_lion(self, quick_entry):
        self.task.next_frame()
        if not self._full():
            return False
        self.check_combat()
        started = time.time()
        if quick_entry:
            # 변주 또는 R 직후에는 평타로 진입 가능.
            self._basic()
        else:
            self.task.mouse_down()
            try:
                self.sleep(self.HEAVY_HOLD)
            finally:
                self.task.mouse_up()
        deadline = time.monotonic() + self.ENTRY_TIMEOUT
        empty_frames = 0
        while time.monotonic() < deadline:
            self.check_combat()
            self.task.next_frame()
            visible, current_index, _ = self.task.in_team()
            if visible and current_index == self.index and not self._full():
                empty_frames += 1
                if empty_frames >= 2:
                    self.logger.info('능양: 사자춤 진입 추정')
                    self.perform_lion_cycle(started)
                    return True
            else:
                empty_frames = 0
            self.sleep(0.08)
        self.logger.debug('능양: 사자춤 진입 미확인')
        return False

    def do_perform(self):
        self.logger.info('능양: 전투 시작 v2 (6돌)')
        if self.has_intro:
            self.wait_intro(time_out=0.9, click=False)
        self.task.next_frame()
        self.check_combat()
        if self.echo_available():
            self.click_echo(time_out=0)
        start = time.monotonic()
        quick_entry = bool(self.has_intro)
        liberation_attempted = False
        entry_attempts = 0
        last_skill = float('-inf')
        ground_started = time.monotonic()
        while time.monotonic() - start < self.GROUND_TIME_OUT:
            self.check_combat()
            self.task.next_frame()
            # R을 회로 소비보다 우선한다. 해방 중 F/평타 연타 금지.
            if (not liberation_attempted and self.task.use_liberation
                    and self.liberation_available()):
                liberation_attempted = True
                if self.click_liberation(send_click=False,
                                         wait_if_cd_ready=0, click_f=False):
                    quick_entry = True
                    entry_attempts = 0
                    self.sleep(0.10)
                    self.task.next_frame()
            if self._full() and entry_attempts < 2:
                entry_attempts += 1
                if self._enter_lion(quick_entry):
                    self.switch_next_char()
                    return
                quick_entry = False
                continue
            # 평타 3단 이상을 노리고 E를 섞되 회로가 차면 즉시 진입.
            now = time.monotonic()
            if (now - ground_started >= 0.9
                    and now - last_skill >= self.GROUND_SKILL_INTERVAL
                    and self.resonance_available()):
                self.send_resonance_key(down_time=self.INPUT_HOLD)
                self.record_resonance_use()
                last_skill = now
                self.task.next_frame()
                if self._full() and entry_attempts < 2:
                    continue
            self._attack(self.GROUND_ATTACK_BLOCK)
            quick_entry = False
        self.logger.info('능양: 지상 사이클 종료')
        self.switch_next_char()

    def perform_lion_cycle(self, started):
        # 시간 정지 보정은 공통 함수에 맡긴다. 버프 만료 시 소모율 반영.
        age = self.time_elapsed_accounting_for_freeze(started)
        buff_at_entry = self._buff_left() + age if self._buff_left() > 0 else 0.0
        duration = min(self.BUFFED_LION_DURATION,
                       self.LION_DURATION + min(buff_at_entry, 10.0) / 2)
        deadline = time.monotonic() + self.BUFFED_LION_DURATION + 3.0
        skill_count = 0
        self.logger.info(f'능양: 사자춤 예상 {duration:.2f}초')
        while time.monotonic() < deadline:
            self.check_combat()
            self.task.next_frame()
            remaining = duration - self.time_elapsed_accounting_for_freeze(started)
            # 평타/E 한 쌍을 넣을 시간이 부족하면 마무리 평타로 전환.
            if remaining <= self.FINISH_WINDOW + self.LION_BASIC_TIME + 0.20:
                break
            self._basic()
            self.sleep(self.LION_BASIC_TIME)
            self.task.next_frame()
            remaining = duration - self.time_elapsed_accounting_for_freeze(started)
            if remaining <= self.FINISH_WINDOW + 0.20:
                break
            if self.resonance_available():
                self.send_resonance_key(down_time=self.INPUT_HOLD)
                self.record_resonance_use()
                skill_count += 1
                # 다음 기본 공격에 6돌 효과가 적용되는 순서 유지.
                self.sleep(min(self.LION_SKILL_TIME,
                               max(0.0, remaining - self.FINISH_WINDOW)))
            else:
                # E가 막혔으면 멈춰 기다리지 않고 평타를 이어간다.
                self._attack(0.2)
        # 협주가 가득 차도 사자춤 도중에는 교체하지 않는다.
        # 잔량 10 미만의 마무리 공격과 마지막 타격을 평타로 유도한다.
        remaining = max(0.0, duration - self.time_elapsed_accounting_for_freeze(started))
        self._attack(min(remaining, 2.0) + self.FINISH_FOLLOW)
        self.logger.info(f'능양: 사자춤 종료, E 입력 {skill_count}회 (명중 미확인)')
