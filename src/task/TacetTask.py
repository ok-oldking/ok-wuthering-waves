from ok import Logger
from ok.task.exceptions import WaitFailedException
from src.task import guide_targets as guide
from src.task.BaseCombatTask import BaseCombatTask, CharRevivedException
from src.task.BaseWWTask import RECHALLENGE_TEXT
from src.task.WWOneTimeTask import WWOneTimeTask
from src.task.task_icons import task_icon

logger = Logger.get_logger(__name__)


class TacetTask(WWOneTimeTask, BaseCombatTask):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.description = "Farms the selected Tacet Suppression, until no stamina. Must be able to teleport (F2)."
        self.name = "🌊 Tacet Suppression"
        self.icon = task_icon('tacet')
        self.group_name = 'Daily Activities'
        self.group_icon = task_icon('category-daily')
        self.support_schedule_task = True
        default_config = {
            'Which Tacet Suppression to Farm': 1,  # starts with 1
        }
        # The new first region has a single Tacet field before Huanglong.
        self.structure = [1, 4, 5, 5, 7]
        self.total_number = sum(self.structure)
        self.target_enemy_time_out = 10
        default_config.update(self.default_config)
        self.config_description = {
            'Which Tacet Suppression to Farm': 'The Tacet Suppression number in the F2 list.',
        }
        self.default_config = default_config
        self.door_walk_method = {  # starts with 0
            0: [],
            1: [],
            2: [],
            3: [],
            4: [],
            5: [],
            6: [],
            7: [],
            8: [],
            9: [],
            10: [["a", 0.3]],
            11: [["d", 0.6]],
            12: [["a", 1.5], ["w", 3], ["a", 2.5]],
        }
        self.stamina_once = 60

    def post_init(self):
        super().post_init()
        guide.install_target_editor(self)

    def run(self):
        super().run()
        self.ensure_main(time_out=180)
        self.wait_in_team_and_world(esc=True)
        self.farm_tacet()

    def farm_tacet(self, daily=False, used_stamina=0, config=None, max_recovery_retries=3,
                   open_entry=None, enter_tacet=None):
        """Farm Tacet Suppression until stamina runs out.

        open_entry/enter_tacet let other tasks reuse this loop from another page:
        open_entry() must show the stamina bar, enter_tacet() must open the team screen.
        Both default to the F2 Tacet list selected by config.
        """
        if config is None:
            config = self.config
        if daily:
            must_use = 180 - used_stamina
        else:
            must_use = 0
        stamina_spent = 0
        self.info_incr('used stamina', 0)
        recovery_retries = 0
        self.realm_entry_at_heal_point = False
        while True:
            self.sleep(1)
            if open_entry is None:
                self.openF2Book("gray_book_boss")
                current, back_up, total = self.get_stamina()
                if current == -1:
                    self.click_relative(0.04, 0.4, after_sleep=1)
                    current, back_up, total = self.get_stamina()
            else:
                open_entry()
                current, back_up, total = self.get_stamina()
            if self.mac_foreground:
                if not daily or must_use < self.stamina_once or current < self.stamina_once:
                    return stamina_spent
            if total < self.stamina_once:
                self.not_enough_stamina()
                return stamina_spent

            if enter_tacet is None:
                self.open_boss_book('wuyin')
                number = config.get(guide.TACET, 1)
                if self.game_lang == 'zh_CN' and abs(self.width / max(1, self.height) - 16/9) <= .02:
                    if not self._enter_guide_target(number):
                        return stamina_spent
                else:
                    self.teleport_to_tacet(number - 1)
            else:
                enter_tacet()
            self.click_team_challenge()
            while True:
                self.wait_in_team_and_world(time_out=120)
                try:
                    self.clear_tacet_and_reach_reward()
                except CharRevivedException:
                    recovery_retries += 1
                    if recovery_retries >= max_recovery_retries:
                        self.log_info(self.tr('farm_tacet: exceeded recovery retries ({max_recovery_retries}), stop farming').format(max_recovery_retries=max_recovery_retries),
                                      notify=True)
                        return stamina_spent
                    self.log_info(self.tr('farm_tacet: death recovered, re-enter from F2 book'))
                    self.realm_entry_at_heal_point = True  # 恢复后站在信标上, 从 F2 直接进本
                    break
                if self.mac_foreground:
                    self.next_frame()
                    if not self.find_f_with_claim_text() or not self.pick_f(handle_claim=False):
                        raise WaitFailedException('Tacet reward is not in reach')
                else:
                    self.pick_f(handle_claim=False)
                self.sleep(2)
                if self.mac_foreground:
                    from src.macos_daily import claim_waveplates
                    can_continue, used = claim_waveplates(self, must_use)
                elif not self.has_claim_stamina():
                    self.esc_cancel()
                    self.log_info(self.tr('is not claim treasure, restart challenge'))
                    continue
                else:
                    can_continue, used = self.use_stamina(once=self.stamina_once, must_use=must_use)
                stamina_spent += used
                self.info_incr('used stamina', used)
                self.sleep(4)
                if self.mac_foreground:
                    from src.task.CultivationTask import CultivationTask
                    cultivation = self.get_task_by_class(CultivationTask)
                    buttons = self.wait_until(cultivation.result_buttons, time_out=10)
                    if not buttons:
                        raise WaitFailedException('Unconfirmed Tacet result')
                    if not can_continue:
                        self.click(buttons['退出副本'], after_sleep=1)
                        self.wait_in_team_and_world(time_out=120)
                        return stamina_spent
                    cultivation.restart_challenge()
                    must_use -= used
                    continue
                if not can_continue:
                    self.click_relative(0.365, 0.853, hcenter=True)
                    self.wait_in_team_and_world(time_out=120)
                    return stamina_spent
                self.rechallenge_tacet()
                must_use -= used

    def walk_to_tacet_reward(self):
        if not self.mac_foreground:
            return self.walk_to_treasure()
        if not self.find_f_with_claim_text():
            self.walk_to_box(self.find_treasure_icon, time_out=8, end_condition=self.find_f_with_claim_text)
        self.sleep(0.5)
        self.next_frame()
        if not self.find_f_with_claim_text():
            raise WaitFailedException('No confirmed Tacet claim prompt')

    def clear_tacet_and_reach_reward(self):
        self.combat_once(target=True)
        try:
            self.walk_to_tacet_reward()
        except WaitFailedException:
            if not self.in_realm() or not self.wait_combat(target=True, time_out=5, raise_if_not_found=False):
                raise
            logger.info("Tacet reward is unavailable and combat is still active. Resuming in the same arena.")
            self.combat_once(target=True, wait_combat_time=5)
            self.walk_to_tacet_reward()

    def find_rechallenge_button(self):
        buttons = self.ocr(0.54, 0.81, 0.72, 0.90, match=RECHALLENGE_TEXT)
        return buttons[0] if buttons else None

    def rechallenge_tacet(self):
        button = self.wait_until(self.find_rechallenge_button, time_out=3, raise_if_not_found=False)
        if button:
            self.click(button, after_sleep=0.2)
        else:
            # Keep the existing button position for game languages outside the OCR patterns.
            self.click_relative(0.640, 0.851, hcenter=True, after_sleep=0.2)
        self.wait_click_skip_dialog_confirm()

    def not_enough_stamina(self, back=True):
        self.log_info(self.tr('used all stamina'))
        if back:
            self.back(after_sleep=1)

    def _enter_guide_target(self, number):
        if type(number) is not int or not 1 <= number <= self.total_number:
            self.log_warning(f'无音区序号无效（{number}），跳过本次无音区')
            self.back(after_sleep=1)
            return False
        self.info_set('Teleport to Tacet Suppression', number)
        for attempt in range(2):
            if attempt:
                self.openF2Book('gray_book_boss')
                self.open_boss_book('wuyin')
            try:
                guide.GuideRows.select(self, number)
            except guide.TargetNotFound:
                state = 'not_found'
            except WaitFailedException:
                # A locked map may have no travel feature, inspect its message.
                state = guide.tacet_destination(self)
            else:
                state = guide.tacet_destination(self)
            if state == 'team':
                return True
            self.screenshot(f'Tacet_{number}_{state}')
            guide.return_to_world(self, f'无音区 {number} 未能确认编队')
            if state == 'locked':
                break
        return False

    def teleport_to_tacet(self, index):
        self.info_set('Teleport to Tacet Suppression', index)
        if not 0 <= index < self.total_number:
            raise IndexError(self.tr('Index out of range, max is {total_number}').format(total_number=self.total_number))
        return self.click_on_book_target(index + 1, self.total_number, self.structure)
