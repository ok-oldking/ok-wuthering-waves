import re
import time
import unicodedata
from dataclasses import dataclass, replace
from functools import cache

from opencc import OpenCC

from ok import CannotFindException, TaskDisabledException, WaitFailedException
from src.task.BaseCombatTask import NotInCombatException
from src.task.DomainTask import DomainTask
from src.task.NightmareNestTask import NestTarget, NightmareNestTask
from src.task.TacetTask import TacetTask
from src.task.task_icons import task_icon


def compact_text(text):
    return re.sub(r'\s+', '', unicodedata.normalize('NFKC', text))


@cache
def _simplifier():
    return OpenCC('t2s')


def material_name(text):
    """OCR may read the same glyph as 決 on one page and 决 on another; compare one form."""
    return _simplifier().convert(compact_text(text))


def parse_quantity(text):
    match = re.fullmatch(r'(\d{1,7})/(\d{1,7})', compact_text(text))
    if match is None or int(match[2]) == 0:
        return None
    return int(match[1]), int(match[2])


@dataclass
class MaterialGoal:
    name: str
    owned: int
    required: int
    material_type: str = ''
    weekly_left: int | None = None

    @property
    def missing(self):
        return max(0, self.required - self.owned)


@dataclass
class MaterialRow:
    material_type: str
    y: float
    quantities: list
    weekly_left: int | None = None


@dataclass
class EchoRow:
    kind: str  # 'tacet' or 'nightmare'
    name: str
    button: object
    defeated: int | None = None
    total: int | None = None

    @property
    def done(self):
        return self.total is not None and self.defeated >= self.total


class CultivationError(RuntimeError):
    pass


class UnreadableRewardDetail(Exception):
    def __init__(self, amount):
        self.amount = amount


class CultivationTask(DomainTask):
    MATERIALS = ('共鸣者突破材料', '技能升级材料')
    MATERIAL_OPTIONS = {
        '共鸣者突破材料': 'Ascension Materials',
        '技能升级材料': 'Skill Materials',
    }
    TACET_OPTION = 'Echo Set Tacet Suppression'
    NIGHTMARE_OPTION = 'Echo Set Nightmare Nest'
    DEFEATED_PATTERN = re.compile(r'已击败残象[:：]?(\d+)/(\d+)')
    ECHO_SCROLLS = 6
    WEEKLY_MATERIAL = '技能升级材料'
    WEEKLY_PATTERN = re.compile(r'本周剩余可收取次数[:：]?(\d+)/\d+')
    CLAIM_COST_PATTERN = re.compile(r'领取奖励需消耗\s*(\d+)\s*点结晶波片')
    REWARD_SLOT_Y = 0.526
    REWARD_SLOT_SPACING = 0.0878
    REWARD_SLOT_INDEX = 4
    COST = 60
    READ_ATTEMPTS = 3
    COMBAT_TIMEOUT = 600
    SOLO_CLICK_ATTEMPTS = 3
    SOLO_RETRY_INTERVAL = 3.0
    EARLY_ACCESS_CHECK_INTERVAL = 1.5

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = 'Cultivation Resource Farm'
        self.description = ('Farm the selected Guidebook cultivation target: Ascension and Skill Materials first, '
                            'then the echo set Tacet Suppression with the remaining Waveplates. '
                            'The echo set Nightmare Nest is always farmed. Simplified Chinese, 16:9.')
        self.icon = task_icon('forgery')
        self.group_name = 'Daily Activities'
        self.group_icon = task_icon('category-daily')
        self.default_config = {
            'Ascension Materials': True,
            'Skill Materials': True,
            self.TACET_OPTION: True,
            self.NIGHTMARE_OPTION: True,
        }
        self.config_description = {
            self.TACET_OPTION: 'Spend Waveplates on the echo set Tacet Suppression once no material row needs them.',
            self.NIGHTMARE_OPTION: 'Clear the echo set Nightmare Nest. Costs no Waveplates.',
        }
        self._combat_deadline = 0
        self._material_claims = 0
        self.goals = []

    def enabled_materials(self):
        return [material_type for material_type in self.MATERIALS
                if self.config.get(self.MATERIAL_OPTIONS[material_type], True)]

    def tacet_enabled(self):
        return self.config.get(self.TACET_OPTION, True)

    def nightmare_enabled(self):
        return self.config.get(self.NIGHTMARE_OPTION, True)

    def pending_materials(self):
        """Material rows that still need Waveplates and can still be claimed this week."""
        pending = []
        for material_type in self.MATERIALS:
            goals = [g for g in self.goals if g.material_type == material_type]
            if not goals or all(g.missing == 0 for g in goals):
                continue
            if self.weekly_left(material_type) == 0:
                continue
            pending.append(material_type)
        return pending

    def material_label(self, material_type):
        return self.tr(self.MATERIAL_OPTIONS[material_type])

    def sleep_check(self):
        if self._combat_deadline and time.monotonic() >= self._combat_deadline:
            raise CultivationError(
                self.tr('Combat exceeded {seconds} seconds. Stopped. Check the team and retry.').format(
                    seconds=self.COMBAT_TIMEOUT))
        super().sleep_check()

    def read_stable(self, reader, label):
        previous = None
        for _ in range(self.READ_ATTEMPTS):
            self.next_frame()
            value = reader()
            if value is not None and value == previous:
                return value
            previous = value
            self.sleep(0.3)
        raise CultivationError(
            self.tr('Failed to read {label}. Stopped. Check the game screen and retry.').format(label=label))

    def open_cultivation(self):
        self.openF2Book('gray_book_boss')
        self.click(0.24, 0.17, after_sleep=1)
        if not self.wait_until(self.is_cultivation_page, time_out=5):
            raise CultivationError(
                self.tr('Cultivation target page did not open. Select a cultivation target in the Guidebook.'))

    def page_headers(self):
        return {compact_text(b.name) for b in self.ocr(0.1, 0.12, 0.7, 0.26)}

    def is_cultivation_page(self):
        texts = self.page_headers()
        # A fully cultivated resonator shows 已完成共鸣者培养 instead of the 所需材料 rows.
        return '培养目标' in texts and bool({'所需材料', '已完成共鸣者培养', '声骸培养'} & texts)

    def has_material_rows(self):
        return '所需材料' in self.page_headers()

    def read_current_stamina(self):
        def read():
            current, _, _ = self.get_stamina()
            return current if current >= 0 else None

        stamina = self.read_stable(read, self.tr('Current Waveplates'))
        self.info_set('current_stamina', stamina)
        return stamina

    def read_remaining_stamina(self):
        def read():
            values = []
            for box in self.ocr(0.48, 0.87, 0.75, 0.97):
                if match := re.fullmatch(r'剩余(\d{1,7})', compact_text(box.name)):
                    values.append(int(match[1]))
            return values[0] if len(values) == 1 else None

        stamina = self.read_stable(read, self.tr('Remaining Waveplates on the result screen'))
        self.info_set('current_stamina', stamina)
        return stamina

    KNOWN_ROW_LABELS = ('共鸣者突破材料', '技能升级材料', '武器与技能素材', '突破材料')

    def read_target_row(self, material_type):
        labels = [b for b in self.ocr(0.36, 0.18, 0.64, 0.75)
                  if compact_text(b.name) == material_type]
        if len(labels) != 1:
            return None
        y = labels[0].center()[1] / self.height
        quantities = []
        weekly_left = None
        for box in self.ocr(0.36, y + 0.01, 0.82, y + 0.075):
            text = compact_text(box.name)
            if (value := parse_quantity(text)) is not None:
                quantities.append((box, value))
            elif weekly_left is None and material_type == self.WEEKLY_MATERIAL:
                if match := self.WEEKLY_PATTERN.search(text):
                    weekly_left = int(match[1])
        quantities.sort(key=lambda entry: entry[0].x)
        if not quantities:
            return None
        return MaterialRow(material_type, y, quantities, weekly_left)

    def is_target_row_absent(self, material_type):
        texts = {compact_text(b.name) for b in self.ocr(0.36, 0.18, 0.64, 0.75)}
        return material_type not in texts and bool(texts & set(self.KNOWN_ROW_LABELS))

    def read_item_detail(self, material_types):
        if isinstance(material_types, str):
            material_types = (material_types,)
        boxes = self.ocr(0.2, 0.08, 0.8, 0.9)
        kinds = [b for b in boxes if compact_text(b.name) in material_types]
        if len(kinds) != 1:
            return None
        kind = kinds[0]
        titles = [b for b in boxes if 0 < kind.y - b.y < self.height * 0.10
                  and abs(b.x - kind.x) < self.width * 0.04]
        owned = []
        for box in boxes:
            if match := re.fullmatch(r'拥有[:：]?(\d{1,7})', compact_text(box.name)):
                owned.append(int(match[1]))
        if not titles or len(owned) != 1:
            return None
        title = max(titles, key=lambda b: b.y)
        return material_name(title.name), owned[0]

    def close_item_detail(self):
        self.click(0.5, 0.94, after_sleep=0.3)

    def read_goals(self):
        if not self.enabled_materials() or not self.has_material_rows():
            self.log_info(self.tr('No Resonator material rows on the cultivation page'))
            return []
        rows = []
        for material_type in self.enabled_materials():
            def read_row(material_type=material_type):
                row = self.read_target_row(material_type)
                if row is None:
                    return 'absent' if self.is_target_row_absent(material_type) else None
                return (tuple(v for _, v in row.quantities), row.weekly_left)

            expected = self.read_stable(
                read_row, self.tr('{material} quantities').format(material=self.material_label(material_type)))
            if expected == 'absent':
                self.log_info(f'{self.material_label(material_type)} row is absent on the cultivation page; skipped')
                continue
            row = self.read_target_row(material_type)
            if row is None or (tuple(v for _, v in row.quantities), row.weekly_left) != expected:
                raise CultivationError(
                    self.tr('{material} quantities changed. Stopped. Run the task again.').format(
                        material=self.material_label(material_type)))
            needs_weekly = any(owned < required for _, (owned, required) in row.quantities)
            if material_type == self.WEEKLY_MATERIAL and needs_weekly and row.weekly_left is None:
                raise CultivationError(
                    self.tr('Weekly claims left for Skill Materials not recognized. Stopped. Check the cultivation target.'))
            rows.append(row)

        goals = []
        for row in rows:
            for box, (owned, required) in row.quantities:
                self.click(box, after_sleep=0.4)
                try:
                    name, actual = self.read_stable(
                        lambda: self.read_item_detail((row.material_type,)), self.tr('Material details'))
                finally:
                    self.close_item_detail()
                if actual != owned or any(g.name == name for g in goals):
                    raise CultivationError(
                        self.tr('Material inventory does not match the cultivation page. Stopped. Check the cultivation target.'))
                goals.append(MaterialGoal(name, actual, required,
                                          row.material_type, row.weekly_left))
        self.report_goals(goals)
        return goals

    def report_goals(self, goals):
        for goal in goals:
            state = self.tr('Met') if goal.missing == 0 else self.tr('{count} missing').format(count=goal.missing)
            if goal.weekly_left is not None:
                state += self.tr(', {count} weekly claims left').format(count=goal.weekly_left)
            self.info_set(goal.name, self.tr('{owned}/{required}, {state}').format(
                owned=goal.owned, required=goal.required, state=state))
            self.log_info(self.tr('Material: {name}, owned {owned}, required {required}, {state}').format(
                name=goal.name, owned=goal.owned, required=goal.required, state=state))

    def weekly_left(self, material_type):
        if material_type != self.WEEKLY_MATERIAL:
            return None
        values = [g.weekly_left for g in self.goals
                  if g.material_type == material_type and g.weekly_left is not None]
        return min(values) if values else 0

    def consume_weekly(self, material_type):
        if material_type != self.WEEKLY_MATERIAL:
            return
        for goal in self.goals:
            if goal.material_type == material_type and goal.weekly_left is not None:
                goal.weekly_left -= 1

    def challenge_destination(self, early_access=True):
        if self.find_one('team_start_challenge'):
            return 'team', None
        buttons = self.ocr(0.55, 0.82, 0.96, 0.98)
        if any('切换地图' in compact_text(b.name) for b in buttons):
            return 'map', None
        solo = [b for b in buttons if compact_text(b.name) == '单人挑战']
        if len(solo) == 1:
            return 'detail', solo[0]
        if early_access and (confirm := self.early_access_confirm()):
            return 'early_access', confirm

    def solo_challenge_button(self):
        buttons = self.ocr(0.55, 0.82, 0.96, 0.98)
        solo = [b for b in buttons if compact_text(b.name) == '单人挑战']
        return solo[0] if len(solo) == 1 else None

    def early_access_confirm(self):
        """Return the confirm button of the "area opened early" story notice."""
        texts = self.ocr(0.2, 0.3, 0.8, 0.7)
        if not any('提前开放' in material_name(b.name) for b in texts):
            return None
        confirm = [b for b in texts if material_name(b.name) == '确认']
        return confirm[0] if len(confirm) == 1 else None

    def enter_solo_challenge(self, solo, settle_delay=0.0):
        """Click 单人挑战, confirm a late early-access notice once, and retry if the click is dropped."""
        if settle_delay > 0:
            self.sleep(settle_delay)
        self.click(solo, after_sleep=1)
        clicks = 1
        last_click = time.monotonic()
        last_notice_check = last_click
        notice_confirmed = False
        deadline = last_click + 20

        def poll():
            nonlocal clicks, last_click, last_notice_check, notice_confirmed
            if self.find_one('team_start_challenge'):
                return True
            now = time.monotonic()
            if not notice_confirmed and now - last_notice_check >= self.EARLY_ACCESS_CHECK_INTERVAL:
                last_notice_check = now
                if confirm := self.early_access_confirm():
                    self.click(confirm, after_sleep=1)
                    notice_confirmed = True
                    last_click = time.monotonic()
                    return False
            if clicks < self.SOLO_CLICK_ATTEMPTS and now - last_click >= self.SOLO_RETRY_INTERVAL:
                if self.early_access_confirm():
                    return False
                if button := self.solo_challenge_button():
                    self.log_info(
                        f'Solo challenge did not open team page; retrying ({clicks + 1}/{self.SOLO_CLICK_ATTEMPTS})')
                    self.click(button, after_sleep=1)
                    clicks += 1
                    last_click = time.monotonic()
            return False

        return bool(self.wait_until(poll, time_out=max(1, deadline - time.monotonic()), raise_if_not_found=False))

    def enter_challenge(self, material_type):
        row = self.read_target_row(material_type)
        if row is None:
            raise CultivationError(
                self.tr('{material} row is missing. Stopped. Check the cultivation target.').format(
                    material=self.material_label(material_type)))
        if material_type == self.WEEKLY_MATERIAL and not row.weekly_left:
            if row.weekly_left is None:
                raise CultivationError(
                    self.tr('Weekly claims left for Skill Materials not recognized. Stopped. Check the cultivation target.'))
            raise CultivationError(self.tr('Skill Materials have 0 weekly claims left'))

        # Missing rows can shift the remaining buttons up. Only use the selected row.
        buttons = [b for b in self.ocr(0.82, row.y - 0.045, 0.98, row.y + 0.045)
                   if compact_text(b.name) in ('前往', '直接挑战')]
        if len(buttons) != 1:
            raise CultivationError(self.tr('Failed to read {label}. Stopped. Check the game screen and retry.').format(
                label=self.material_label(material_type)))
        self.click(buttons[0], after_sleep=1)
        destination, solo = self.wait_until(self.challenge_destination, time_out=20) or (None, None)
        after_early_access = destination == 'early_access'
        if after_early_access:
            # Confirm once; the notice may still be fading out on the next frames.
            self.click(solo, after_sleep=1)
            destination, solo = self.wait_until(
                lambda: self.challenge_destination(early_access=False), time_out=20) or (None, None)
        if destination == 'map':
            raise CultivationError(self.tr('The map opened instead of the challenge. Check the cultivation target.'))
        team_ready = destination == 'team'
        if destination == 'detail' and material_type == self.WEEKLY_MATERIAL:
            if after_early_access:
                team_ready = self.enter_solo_challenge(solo, settle_delay=0.5)
            else:
                self.click(solo, after_sleep=1)
                team_ready = self.wait_feature('team_start_challenge', time_out=20, raise_if_not_found=False)
        if not team_ready:
            raise CultivationError(self.tr('Team page did not open. Stopped. Check the selected challenge.'))
        self.click_team_challenge()
        self.wait_in_team_and_world(time_out=self.teleport_timeout)

    def fight(self):
        self._combat_deadline = time.monotonic() + self.COMBAT_TIMEOUT
        try:
            self.combat_once(wait_combat_time=30, target=True)
        finally:
            self._combat_deadline = 0
            self.reset_combat_state('cultivation combat ended')

    def collect_optional_echo(self):
        try:
            if self.pick_echo():
                return
            # 残像聚落的找声骸方法：先向前找，再转向扫描。
            if self.walk_find_echo(time_out=5, backward_time=2.5):
                return
            self.yolo_find_echo(turn=True, use_color=False, time_out=30)
        except TaskDisabledException:
            raise
        except Exception as error:
            self.log_warning(
                self.tr('Echo pickup incomplete, continuing to claim materials: {error}').format(error=error))
        finally:
            for key in ('w', 'a', 's', 'd'):
                self.send_key_up(key)

    def result_buttons(self):
        buttons = {compact_text(b.name): b for b in self.ocr(0.25, 0.78, 0.76, 0.90)}
        if '退出副本' in buttons and '重新挑战' in buttons:
            return buttons
        return None

    def read_claim_cost(self):
        for box in self.ocr(0.25, 0.4, 0.75, 0.55, match=self.CLAIM_COST_PATTERN):
            if match := self.CLAIM_COST_PATTERN.search(box.name):
                return int(match[1])
        return None

    def has_claim_stamina(self):
        # 部分培养目标副本的领奖弹窗没有 claim_stamina_sign，改认弹窗文字。
        return not self.in_team()[0] and (self.find_one('claim_stamina_sign') or
                                          self.read_claim_cost() is not None)

    def confirm_single_claim(self):
        self.sleep(1)
        claim_cost = self.read_claim_cost()
        if claim_cost is None:
            # 带双倍选项的弹窗，左键为单倍领取。
            self.click_dialog_left_button()
        elif claim_cost == self.COST:
            self.click_dialog_right_button()
        else:
            raise CultivationError(
                self.tr('Claim costs {cost} Waveplates, expected {expected}. Stopped.').format(
                    cost=claim_cost, expected=self.COST))

    def claim_reward(self):
        for _ in range(2):
            if self.has_claim_stamina():
                break
            try:
                self.walk_to_treasure()
            except WaitFailedException as error:
                raise CultivationError(
                    self.tr('Reward chest not found. Stopped. Make sure the battle has ended.')) from error
            self.pick_f(handle_claim=False)
            if self.wait_until(self.has_claim_stamina, time_out=3):
                break
        if not self.has_claim_stamina():
            raise CultivationError(self.tr('Claim dialog did not open. Stopped. Check the reward chest.'))
        before = self.read_current_stamina()
        if before < self.COST:
            self.send_key('esc', after_sleep=0.5)
            raise CultivationError(self.tr('Waveplates below {cost}. Claim cancelled.').format(cost=self.COST))
        self.confirm_single_claim()
        # 确认后只等待领取结果，避免延迟到账时重复扣费。
        if not self.wait_until(self.result_buttons, time_out=15):
            raise CultivationError(
                self.tr('Claim result not confirmed. Stopped. Check the rewards before running again.'))
        return before

    def read_reward_slot(self):
        # Small multipliers can disappear in a full-screen OCR pass. Require
        # an evenly spaced row before using its count to locate slot 5.
        for region in ((0.12, 0.40, 0.89, 0.68), (0.15, 0.54, 0.85, 0.60), (0.18, 0.55, 0.82, 0.595)):
            slots = []
            for box in self.ocr(*region):
                if match := re.fullmatch(r'[xX×]([1-9]\d{0,6})', compact_text(box.name)):
                    slots.append((box.center()[0] / self.width, int(match[1]), (box.x + box.width) / self.width))
            if not self.REWARD_SLOT_INDEX < len(slots) <= 12:
                continue
            slots.sort()
            first = 0.5 - (len(slots) - 1) / 2 * self.REWARD_SLOT_SPACING
            # Quantities are right-aligned inside each card.
            if all(-0.01 <= x - (first + i * self.REWARD_SLOT_SPACING) <= 0.04
                   for i, (x, _, _) in enumerate(slots)):
                return first + self.REWARD_SLOT_INDEX * self.REWARD_SLOT_SPACING, slots[self.REWARD_SLOT_INDEX][1]

            # #1985: in the clipped eight-card layout only seven quantities
            # are visible. Check every right edge, independent of digit count,
            # so a missing middle card cannot shift the target by one slot.
            if len(slots) == 7:
                first_visible = 0.209
                if all(0.024 <= right - (first_visible + i * self.REWARD_SLOT_SPACING) <= 0.039
                       for i, (_, _, right) in enumerate(slots)):
                    return first_visible + self.REWARD_SLOT_INDEX * self.REWARD_SLOT_SPACING, slots[self.REWARD_SLOT_INDEX][1]

    def read_reward_inventory(self, material_type):
        targets = [g for g in self.goals if g.material_type == material_type]
        if len(targets) != 1:
            raise CultivationError(
                self.tr('Unexpected cultivation material count. Stopped. Check the cultivation target.'))
        slot_x, amount = self.read_stable(self.read_reward_slot, self.tr('Reward material inventory'))
        self.click(slot_x, self.REWARD_SLOT_Y, name='奖励槽5', after_sleep=0.4)
        try:
            name, owned = self.read_stable(
                lambda: self.read_item_detail((material_type,)), self.tr('Reward material inventory'))
        except CultivationError as error:
            self.screenshot('cultivation_reward_detail')
            raise UnreadableRewardDetail(amount) from error
        finally:
            self.close_item_detail()
        target = targets[0]
        if name != target.name:
            raise CultivationError(
                self.tr('Reward slot 5 is {name}, not a target material. Stopped. Check the rewards.').format(
                    name=name))
        if owned != target.owned + amount:
            raise CultivationError(
                self.tr('Material inventory does not match the cultivation page. Stopped. Check the cultivation target.'))
        return {name: owned}

    def recheck_reward_inventory(self, material_type, amount):
        # The result popup was unreadable. Verify the actual stock independently
        # against both the cultivation row and its item details before re-entry.
        self.leave_challenge()
        self.open_cultivation()
        current = self.read_goals()
        expected = [replace(g, owned=g.owned + amount) if g.material_type == material_type else g
                    for g in self.goals]
        if current != expected:
            raise CultivationError(
                self.tr('Material inventory does not match the cultivation page. Stopped. Check the cultivation target.'))
        return {g.name: g.owned for g in current if g.material_type == material_type}

    def update_goals(self, inventory):
        if not set(inventory) <= {g.name for g in self.goals}:
            raise CultivationError(self.tr('Unknown material in the reward inventory. Stopped. Check the rewards.'))
        if any(inventory[g.name] < g.owned for g in self.goals if g.name in inventory):
            raise CultivationError(
                self.tr('Reward inventory is lower than before the claim. Stopped. Check the materials.'))
        if not any(inventory[g.name] > g.owned for g in self.goals
                   if g.name in inventory and g.missing):
            raise CultivationError(
                self.tr('Target materials did not increase after the claim. Stopped. Check the rewards.'))
        for goal in self.goals:
            if goal.name in inventory:
                goal.owned = inventory[goal.name]
        self.report_goals(self.goals)

    def restart_challenge(self):
        buttons = self.result_buttons()
        if buttons is None:
            raise CultivationError(self.tr('Result screen closed before restarting. Stopped.'))
        self.click(buttons['重新挑战'], after_sleep=1)
        self.wait_click_skip_dialog_confirm()
        self.wait_in_team_and_world(time_out=self.teleport_timeout)

    def leave_challenge(self):
        if buttons := self.result_buttons():
            self.click(buttons['退出副本'], after_sleep=1)
            if not self.wait_until(self.in_world, time_out=self.teleport_timeout):
                raise CultivationError(self.tr('Leaving the challenge timed out. Return to the open world manually.'))
        else:
            self.make_sure_in_world()

    def verify_claim(self, material_type, before):
        """Return remaining Waveplates and whether we are still on the result screen."""
        unreadable_amount = None
        try:
            inventory = self.read_reward_inventory(material_type)
        except UnreadableRewardDetail as error:
            unreadable_amount = error.amount
        remaining = self.read_remaining_stamina()
        if remaining > before - self.COST + 1:
            raise CultivationError(
                self.tr('Remaining Waveplates after the claim not confirmed. Stopped. Check the rewards.'))
        self.consume_weekly(material_type)
        if unreadable_amount is not None:
            inventory = self.recheck_reward_inventory(material_type, unreadable_amount)
        self.update_goals(inventory)
        return remaining, unreadable_amount is None

    def farm(self, stamina):
        # 上限只限制消耗；完成状态始终以领取后的实际库存为准。
        max_claims = stamina // self.COST
        pending = self.pending_materials()
        for material_type in self.MATERIALS:
            if material_type not in pending and self.weekly_left(material_type) == 0 and any(
                    g.missing for g in self.goals if g.material_type == material_type):
                self.log_info(self.tr('{material} has 0 weekly claims left, skipped').format(
                    material=self.material_label(material_type)))
        if not pending:
            if all(g.missing == 0 for g in self.goals):
                self.info_set(self.tr('Stop Reason'), self.tr('Cultivation materials meet the target'))
            else:
                self.info_set(self.tr('Stop Reason'), self.tr('Skill Materials have 0 weekly claims left'))
            return
        weekly_exhausted = False
        for index, material_type in enumerate(pending):
            if max_claims <= 0:
                self.info_set(self.tr('Stop Reason'), self.tr('Waveplate budget from the task start is used up'))
                return
            self.enter_challenge(material_type)
            while True:
                for attempt in range(2):
                    try:
                        self.fight()
                        break
                    except (NotInCombatException, CannotFindException, WaitFailedException) as error:
                        self.log_warning(self.tr('Challenge not completed, attempt {attempt}: {error}').format(
                            attempt=attempt + 1, error=error))
                        if attempt == 1:
                            raise CultivationError(
                                self.tr('Challenge failed 2 times in a row. Stopped. Check the team.')) from error
                        self.make_sure_in_world()
                        self.open_cultivation()
                        current = self.read_goals()
                        if [(g.name, g.required, g.owned, g.material_type, g.weekly_left)
                            for g in current] != [
                                (g.name, g.required, g.owned, g.material_type, g.weekly_left)
                                for g in self.goals]:
                            raise CultivationError(
                                self.tr('Cultivation target or inventory changed after a failed challenge. Stopped.'))
                        self.goals = current
                        if self.read_current_stamina() < self.COST:
                            self.info_set(self.tr('Stop Reason'), self.tr('Waveplates below {cost}').format(cost=self.COST))
                            return
                        self.enter_challenge(material_type)
                self.collect_optional_echo()
                before = self.claim_reward()
                remaining, on_result_screen = self.verify_claim(material_type, before)
                self.info_incr('used stamina', self.COST)
                self._material_claims += 1
                max_claims -= 1
                if all(g.missing == 0 for g in self.goals
                       if g.material_type == material_type):
                    if all(g.missing == 0 for g in self.goals):
                        self.info_set(self.tr('Stop Reason'), self.tr('Cultivation materials meet the target'))
                        return
                    break
                if remaining < self.COST:
                    self.info_set(self.tr('Stop Reason'), self.tr('Waveplates below {cost}').format(cost=self.COST))
                    return
                if max_claims <= 0:
                    self.info_set(self.tr('Stop Reason'), self.tr('Waveplate budget from the task start is used up'))
                    return
                if self.weekly_left(material_type) == 0:
                    weekly_exhausted = True
                    self.log_info(self.tr('{material} weekly claims used up, row finished').format(
                        material=self.material_label(material_type)))
                    break
                if on_result_screen:
                    self.restart_challenge()
                else:
                    self.enter_challenge(material_type)
            if index + 1 < len(pending) and on_result_screen:
                self.leave_challenge()
                self.open_cultivation()
        if weekly_exhausted and any(g.missing for g in self.goals):
            self.info_set(self.tr('Stop Reason'), self.tr('Skill Materials have 0 weekly claims left'))

    # ---- Echo set rows (声骸培养): Tacet Suppression and Nightmare Nest ----

    def parse_echo_rows(self, boxes):
        right = [b for b in boxes if b.x > self.width * 0.35]
        buttons = [b for b in right if compact_text(b.name) == '直接挑战']
        rows = []
        for label in right:
            text = compact_text(label.name)
            cy = label.center()[1]
            y_anchor = label.y
            if re.fullmatch(r'.+无音区I?', text):
                kind = 'tacet'
            elif text.endswith('聚落') and len(text) > 2 and not text.startswith('产出'):
                kind = 'nightmare'  # OCR may read 梦魇 as 梦魔, so match the suffix only
            else:
                # Long echo row names (e.g. 加拉尔冠阶无音\n区) can wrap onto two OCR boxes.
                continuations = [
                    b for b in right
                    if b is not label
                    and 0 < b.y - label.y < self.height * 0.065
                    and abs(b.x - label.x) < self.width * 0.05
                    and compact_text(b.name) != '直接挑战'
                    and not self.DEFEATED_PATTERN.search(compact_text(b.name))
                ]
                if not continuations:
                    continue
                next_box = min(continuations, key=lambda b: b.y - label.y)
                merged = text + compact_text(next_box.name)
                if re.fullmatch(r'.+无音区I?', merged):
                    kind = 'tacet'
                elif merged.endswith('聚落') and not merged.startswith('产出'):
                    kind = 'nightmare'
                else:
                    continue
                text = merged
                cy = (cy + next_box.center()[1]) / 2
                y_anchor = next_box.y
            near = [b for b in buttons if abs(b.center()[1] - cy) < self.height * 0.06]
            if not near:
                continue
            row = EchoRow(kind, text, min(near, key=lambda b: abs(b.center()[1] - cy)))
            if kind == 'nightmare':
                for box in right:
                    if 0 < box.y - y_anchor < self.height * 0.08:
                        if match := self.DEFEATED_PATTERN.search(compact_text(box.name)):
                            row.defeated, row.total = int(match[1]), int(match[2])
            rows.append(row)
        return rows

    def find_echo_row(self, kind):
        """Open the cultivation page and return the first echo row of this kind, scrolling down if needed."""
        self.open_cultivation()
        for attempt in range(self.ECHO_SCROLLS + 1):
            self.next_frame()
            rows = [r for r in self.parse_echo_rows(self.ocr(0.35, 0.12, 0.99, 0.95)) if r.kind == kind]
            if rows:
                return rows[0]
            if attempt < self.ECHO_SCROLLS:
                self.scroll_relative(0.68, 0.6, -5)
                self.sleep(1)
        return None

    def enter_echo_row(self, kind):
        row = self.find_echo_row(kind)
        if row is None:
            raise CultivationError(self.tr('Echo set row disappeared. Stopped. Check the cultivation target.'))
        self.click(row.button, after_sleep=1)
        if not self.wait_feature('team_start_challenge', time_out=20, raise_if_not_found=False):
            raise CultivationError(self.tr('Team page did not open. Stopped. Check the selected challenge.'))

    def farm_nightmare_row(self):
        row = self.find_echo_row('nightmare')
        if row is None:
            self.log_info(self.tr('No echo set Nightmare Nest on the cultivation page'))
            return False
        if row.done:
            self.log_info(self.tr('{name} already cleared ({defeated}/{total})').format(
                name=row.name, defeated=row.defeated, total=row.total))
            return False
        self.log_info(self.tr('Farm echo set Nightmare Nest {name} ({defeated}/{total})').format(
            name=row.name, defeated=row.defeated, total=row.total))
        nightmare = self.get_task_by_class(NightmareNestTask)
        nightmare._capture_mode = False
        nightmare._capture_success = False
        nightmare.combat_nest(NestTarget(row.button, f'cultivation:{row.name}'))
        self.ensure_main(time_out=60)
        after = self.find_echo_row('nightmare')
        if after is not None and after.total is not None:
            self.info_set(self.tr('Nightmare Nest'), f'{after.defeated}/{after.total}')
        self.ensure_main(time_out=30)
        return True

    def farm_tacet_row(self, daily=False, used_stamina=0):
        row = self.find_echo_row('tacet')
        if row is None:
            self.log_info(self.tr('No echo set Tacet Suppression on the cultivation page'))
            self.ensure_main(time_out=30)
            return 0
        if not daily and self.read_current_stamina() < self.COST:
            self.info_set(self.tr('Stop Reason'), self.tr('Waveplates below {cost}').format(cost=self.COST))
            self.ensure_main(time_out=30)
            return 0
        self.log_info(self.tr('Farm echo set Tacet Suppression {name}').format(name=row.name))
        tacet = self.get_task_by_class(TacetTask)
        spent = tacet.farm_tacet(daily=daily, used_stamina=used_stamina, config=tacet.config,
                                 open_entry=self.open_cultivation,
                                 enter_tacet=lambda: self.enter_echo_row('tacet'))
        self.info_incr('used stamina', spent)
        self.info_set(self.tr('Stop Reason'), self.tr('Waveplates used on echo set Tacet Suppression'))
        self.ensure_main(time_out=60)
        return spent

    # ---- Entry points ----

    def farm_materials(self, daily=False, budget=None):
        """Spend Waveplates on unmet Ascension/Skill rows. Returns Waveplates spent."""
        self._material_claims = 0
        self.open_cultivation()
        self.goals = self.read_goals()
        if not self.pending_materials():
            if self.goals and all(g.missing == 0 for g in self.goals):
                self.info_set(self.tr('Stop Reason'), self.tr('Cultivation materials meet the target'))
            self.ensure_main(time_out=30)
            return 0
        stamina = self.read_current_stamina()
        if stamina < self.COST:
            self.info_set(self.tr('Stop Reason'), self.tr('Waveplates below {cost}').format(cost=self.COST))
            self.ensure_main(time_out=30)
            return 0
        self.farm(stamina if budget is None else min(stamina, budget))
        self.leave_challenge()
        return self._material_claims * self.COST

    def farm_cultivation(self, daily=False, used_stamina=0):
        """Nightmare Nest (free), then material rows, then Tacet with what is left.

        Returns Waveplates spent. Raises after leaving any challenge when a step fails.
        """
        self._combat_deadline = 0
        self.goals = []
        try:
            if self.game_lang != 'zh_CN' or abs(self.width / self.height - 16 / 9) > 0.01:
                raise CultivationError(
                    self.tr('This task supports Simplified Chinese and 16:9 only. Adjust and retry.'))
            self.make_sure_in_world()
            if not (self.enabled_materials() or self.tacet_enabled() or self.nightmare_enabled()):
                self.info_set(self.tr('Stop Reason'), self.tr('No material row enabled'))
                return 0
            if self.nightmare_enabled():
                self.farm_nightmare_row()
            spent = 0
            if self.enabled_materials():
                if daily and self.mac_foreground:
                    spent += self.farm_materials(daily=True, budget=180 - used_stamina)
                else:
                    spent += self.farm_materials(daily=daily)
            # Tacet only gets Waveplates once no material row can use them.
            if self.tacet_enabled() and not self.pending_materials():
                spent += self.farm_tacet_row(daily=daily, used_stamina=used_stamina + spent)
            return spent
        except TaskDisabledException:
            raise
        except Exception as error:
            self._combat_deadline = 0
            self.reset_combat_state('cultivation failed')
            self.info_set(self.tr('Stop Reason'), str(error))
            self.screenshot('cultivation_failed')
            try:
                self.leave_challenge()
            except TaskDisabledException:
                raise
            except Exception as exit_error:
                self.log_warning(self.tr('Failed to return to the open world. Exit manually: {error}').format(
                    error=exit_error))
            raise
        finally:
            self._combat_deadline = 0

    def run(self):
        self.info_set('used stamina', 0)
        super().run()
        self.farm_cultivation()
