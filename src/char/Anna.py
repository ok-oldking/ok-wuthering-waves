import time

from src.Labels import Labels
from src.char.BaseChar import BaseChar


class Anna(BaseChar):
    """Build Bloodthirst and pass Bloodbathed to the incoming Resonator."""

    def pyre_ready(self):
        return bool(self.task.find_one(Labels.anna_pyre, threshold=0.75))

    def eclipse_ready(self):
        return bool(self.task.find_one(Labels.anna_eclipse, threshold=0.75))

    def in_phantom(self):
        # The rose stays in the centre of the gauge even under a skill cooldown.
        return bool(self.task.find_one(Labels.anna_phantom, threshold=0.58))

    def cast_enhanced(self, ready):
        # Both enhanced skills replace E even while the previous E is cooling
        # down. Retry a swallowed press only while that same icon is visible.
        start = time.time()
        pressed = False
        while ready():
            if self.time_elapsed_accounting_for_freeze(start) >= 2.5:
                return False
            self.check_combat()
            self.send_resonance_key(post_sleep=0.12)
            if not pressed:
                self.record_resonance_use()
                pressed = True
            self.task.next_frame()
        return pressed

    def enter_phantom(self):
        if self.eclipse_ready() or self.in_phantom():
            return True
        if not self.pyre_ready():
            # Intro + one E replaces the skill immediately. Repeating E
            # here can queue Pyre before the extra basic attacks finish.
            if self.resonance_available():
                self.send_resonance_key(post_sleep=0.15)
                self.record_resonance_use()
            if not self.continues_click_until(self.pyre_ready, time_out=7):
                return False
        # With Liberation on cooldown an Intro can fill Gluttony at just
        # 20 Concerto. Build the missing energy before Waltz IV starts the
        # eight-second Outro window, while the normal chain is still available.
        if self.pyre_ready() and self.get_current_con() < 0.4:
            self.continues_click_until(lambda: self.get_current_con() >= 0.4, time_out=4)
        if self.pyre_ready() and not self.cast_enhanced(self.pyre_ready):
            return False
        return bool(self.task.wait_until(self.in_phantom, time_out=1.5, pre_action=self.check_combat))

    def do_perform(self):
        # https://ww.nanoka.cc/character/1213/ — Intro resets the form and
        # supplies 70 Gluttony. Rosette Voracity supplies the remaining 30.
        if self.has_intro:
            # The skill icons light up before the Intro accepts Liberation.
            self.continues_normal_attack(1.2)
        self.click_echo(time_out=0)
        self.click_liberation(wait_if_cd_ready=0, click_f=False)
        if self.enter_phantom():
            if not self.eclipse_ready():
                self.click_resonance(send_click=False, time_out=1)
                # Short taps reach Waltz IV and spend up to 40 Bloodthirst
                # for the Outro buff. Holding can branch into Finale instead.
                self.continues_click_until(self.eclipse_ready, time_out=6)
            if self.eclipse_ready() and self.cast_enhanced(self.eclipse_ready):
                # Eclipse locks switching during its attack.
                self.sleep(1.5)
            if not self.is_con_full():
                # Allow a final chain if Eclipse left the ring just short.
                self.continues_normal_attack(4, until_con_full=True)
        self.switch_next_char()
