import re
import statistics
import time
from dataclasses import replace

import cv2
import numpy as np

from ok import Icon
from src.task.BaseWWTask import BaseWWTask
from src.task.WWOneTimeTask import WWOneTimeTask
from src.task.square_up.chain import ROW, ChainMixin
from src.task.square_up.effects import parse_effect
from src.task.square_up.emblems import DEFAULT, EMBLEMS, emblem_rules
from src.task.square_up.setup import DETAILS, DIFFICULTIES, MANUAL, SetupMixin
from src.task.square_up.strategy import Policy, Rules
from src.task.square_up.texts import both, simplify
from src.task.square_up.vision import read_dice, read_elixir

ROLL_BUTTON, PROMPT = (.72, .78, .88, .92), (.34, .19, .66, .26)
REROLL, END = (.704, .84), (.814, .84)
# Keep the opponent's heart icon out of OCR: it can appear as a leading 2.
SCORE, ENEMY_HP, OWN_HP = (.42, .72, .58, .84), (.714, .24, .8, .31), (.24, .84, .33, .9)
ENERGY = (.085, .84, .12, .885)   # Energy shown under Emblem of Flare, such as 3/7
SPEED = (.77, .03, .865, .09)     # Speed button in the top right corner
RULES_TITLE = (.06, .28, .32, .36)
RULES_CONFIRM = (.44, .88, .56, .95)
EMBLEM_TITLE = r'(?i:^(残[象像]徽记和收藏品|TD Emblems and Curios)$)'
DEADLY = 10 ** 6         # Cost of a choice that would defeat ourselves
MAX_HP = 7000            # A higher number for our HP is a misread; it is 6500 at the highest Fate Level, 6900 with a curio
GAMBLE = 3000            # When about to lose, only gamble on a kill if the opponent has at most this much HP


def guided_dice(frame):
    """The advanced tutorial's gold border crosses the digit labels. Read the raised faces instead."""
    if not isinstance(frame, np.ndarray):
        return []
    h, w = frame.shape[:2]
    left, top = round(.315 * w), round(.365 * h)
    strip = frame[top:round(.51 * h), left:round(.685 * w), :3]
    mask = (strip.min(axis=2) > 150).astype(np.uint8)
    faces = []
    for x, y, width, height, area in cv2.connectedComponentsWithStats(mask)[2][1:]:
        if not (.027 < width / w < .05 and .05 < height / h < .09 and area > .0011 * w * h):
            continue
        cx, edge = (left + x + width / 2) / w, (top + y) / h
        if not (.395 < edge < .416 or .422 < edge < .437):
            return []
        faces.append((cx, edge + .03, edge < .416))
    faces.sort()
    if len(faces) != 6 or any(abs(x - (.367 + i * .053)) > .022 for i, (x, _, _) in enumerate(faces)):
        return []
    return faces


def guided_control(frame):
    """Return the highlight center and whether it covers the whole tutorial board."""
    if not isinstance(frame, np.ndarray):
        return None
    h, w = frame.shape[:2]
    gold = cv2.inRange(frame[:, :, :3], (0, 135, 195), (135, 235, 255))
    contours, _ = cv2.findContours(gold, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    for contour in contours:
        x, y, width, height = cv2.boundingRect(contour)
        cx, cy = (x + width / 2) / w, (y + height / 2) / h
        panel = (.19 < cx < .24 and .32 < cy < .37 and .18 < width / w < .23 and .45 < height / h < .54)
        # A single kept die or a vertical stack after a scoring combination.
        kept = .24 < cx < .28 and .13 < cy < .26 and .05 < width / w < .10 and .09 < height / h < .31
        # The frame pulses between about 60 and 96 pixels high at 1080p.
        score_strip = (.48 < cx < .52 and .67 < cy < .72 and .44 < width / w < .49 and .05 < height / h < .10)
        total = (.48 < cx < .52 and .77 < cy < .81 and .32 < width / w < .37 and .165 < height / h < .24)
        banner = (.47 < cx < .52 and .45 < cy < .51 and .53 < width / w < .59 and .57 < height / h < .65)
        if cv2.contourArea(contour) < .9 * width * height:
            continue
        # Both curio tutorial pages leave the dice and selection prompt visible underneath.
        curio = .09 < cx < .115 and .88 < cy < .91 and .065 < height / h < .09 and .9 < width / height < 1.1
        effect = .82 < cx < .86 and .44 < cy < .48 and .23 < width / w < .27 and .65 < height / h < .72
        if curio or effect:
            top, left, right = (.785, .04, .25) if curio else (.045, .72, .96)
            tip = frame[round(top * h):round((top + .045) * h), round(left * w):round(right * w), :3]
            if tip.size and (tip.min(axis=2) > 225).mean() > .35:
                return cx, cy, False
            continue
        if banner:
            tip = frame[round(.10 * h):round(.16 * h), x:x + width, :3]
            if tip.size and (tip.min(axis=2) > 225).mean() > .35:
                return cx, cy, True
            continue
        if not (panel or kept or score_strip or total) and not (.09 * h < height < .21 * h and .9 < width / height < 1.1):
            continue
        die = .30 < cx < .70 and .43 < cy < .49
        button = abs(cy - END[1]) < .03 and min(abs(cx - p[0]) for p in (REROLL, END)) < .03
        rules = .08 < cx < .115 and .16 < cy < .195
        if not (die or button or kept or rules or panel or score_strip or total):
            continue
        # Most tips are above the highlight. Kept dice have a caption below them.
        if total or score_strip:
            # Anchor to the stationary caption, not the animated edge.
            top = .63 if total else .59
            tip = frame[round(top * h):round((top + .038) * h), x:x + width, :3]
        elif kept:
            tip = frame[y + height + round(.02 * h):y + height + round(.065 * h), x:x + width, :3]
        else:
            tip = frame[y - round(.06 * h):y - round(.015 * h), x:x + width, :3]
        if tip.size and (tip.min(axis=2) > 225).mean() > .35:
            return cx, cy, False
        if button and cx > .76:  # The finishing instruction sits to the left of Bank.
            mid = y + height // 2
            tip = frame[mid - round(.02 * h):mid + round(.02 * h), x - round(.18 * w):x, :3]
            if tip.size and (tip.min(axis=2) > 225).mean() > .35:
                return cx, cy, False
    return None


class SquareUpTask(SetupMixin, ChainMixin, WWOneTimeTask, BaseWWTask):
    """Wait for the player's challenge or match and play through settlement."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = '🎲 Square Up: Game of Fate'
        self.group_name = 'Event Tasks'
        self.group_icon = Icon.GAME
        self.description = ('Click Run, then open the challenge page or enter a match. The task uses your settings to '
                            'prepare and play, then stops after the results. Click Stop to cancel at any time. '
                            'Supports Simplified Chinese, Traditional Chinese, and English game clients.')
        self.supported_languages = ['zh_CN', 'zh_TW', 'en_US']
        self.default_config.update({
            'Difficulty': 'Easy', 'Auto Loadout': True, 'Emblem': EMBLEMS[DEFAULT], 'Emblem Level': 1,
            ROW: False, 'Duel Wager': 'Minimum', 'Manfred Emblem Chain': False, 'Close Results Screen': True, 'Switch to 2x Speed': True,
            '_auto_emblem': [], '_auto_build': [], '_auto_slot': '', '_auto_curios': [], '_owned_dice': [], '_owned_curios': [],
            '_chain_done': [], '_duels_won': [], '_duels_open': []})
        self.config_type['Emblem'] = {'type': 'drop_down', 'options': list(EMBLEMS.values())}
        self.config_type['Duel Wager'] = {'type': 'drop_down', 'options': ['Minimum', 'Maximum']}
        self.config_type['Difficulty'] = {'type': 'drop_down', 'options': [MANUAL, *DIFFICULTIES]}
        self.config_description.update({
            'Difficulty': 'Selected and started once the challenge page is open. '
                          'Ranked opponents have no difficulty and are started directly. '
                          'A Duel wagers Old Bottle Caps as long as the opponent has any left; a lost Duel is not replayed.',
            ROW: 'Beat the opponent on Hard, then come back and beat them in a Duel, skipping what is already won. '
                 'Opponents without Hard go straight to a Duel. Every Duel wagers Old Bottle Caps, which are gone if you lose. '
                 'Hard is retried after a loss, up to 6 in a row; a Duel is not, and after a lost or interrupted one you have to '
                 'open the page twice to wager again. Difficulty is ignored while this is on.',
            'Duel Wager': 'How many Old Bottle Caps to wager in each Duel. A lost Duel costs them.',
            'Switch to 2x Speed': 'Switch to 2x speed when a match runs at 1x',
            'Auto Loadout': "Equip unlocked dice that suit the opponent's rules. Uses a new preset and leaves yours unchanged. "
                            'Do not switch presets in the game while this is on.',
            'Emblem': 'Emblem used by Auto Loadout; Emblem of Fate is used if it is locked. '
                      'If you equip your own loadout, choose the emblem you are wearing.',
            'Manfred Emblem Chain': 'Beat Manfred once with each of six emblems. Turn this on, walk up to him and open the '
                                    'challenge page; the rest is automatic. Turns itself off when finished.',
            'Emblem Level': 'Filled in by Auto Loadout. If you equip your own loadout, enter the emblem level (1-3).',
        })
        self._policies = {}
        self._reset_run()

    def _reset_run(self):
        self._finished = False
        self._details_seen = self._details_since = 0
        self._prepared = self._facing_boss = self._in_match = False
        self._auto_started = ''     # Difficulty (or 'ranked') this task started the match with; empty if the player started it
        self._known_effect = ''     # Special effect read on the challenge page, in case the one in the match is missed
        self._started_at = 0        # When this task last started a match
        self._reset_chain()
        self._reset_match()

    def _reset_match(self):
        self._guided_selected = -1
        self._last_banner = None
        self._intro_action = None
        self._active_until = 0      # Recently in a match; the results screen is only clicked while this holds
        self._turn_score, self._enemy, self._skipped_hand = 0, None, None
        self._effect = ''           # Original text of the opponent's special effect
        self._turn = 0              # Number of our current turn
        self._own, self._own_max = None, 0      # Our remaining HP as last read, and the highest seen
        self._hits, self._hit_seen = [], None      # Damage taken in each opponent turn; (turn, HP) when last recorded
        self._combo = False         # Whether a Combo was triggered this turn
        self._blazing = False       # Emblem of Flare: whether Blazing State is active
        self._elixir, self._elixir_left = 0, 4      # Elixir Number, and how many times it can still trigger this turn
        self._counted = False       # The result of this match has been counted
        self._result_until = 0     # Allow Next to retry and the rewards page to appear
        self._replay = False        # Lost, so click Challenge Again
        self._roll_seen = 0         # When the Roll button was last seen
        self._speed_clicks = 0      # How often the speed button was clicked this match
        self._enemy_max = 0         # Highest opponent HP seen
        self._size, self._first_roll = 6, False   # Some opponents give both sides an extra die

    # ---- Reading the screen ----
    def fix_texts(self, detected_boxes):
        super().fix_texts(detected_boxes)
        for detected_box in detected_boxes:
            detected_box.name = simplify(detected_box.name)

    def _has(self, region, pattern):
        boxes = self.ocr(*region, match=re.compile(both(pattern)))
        return boxes[0] if boxes else None

    def _number(self, region):
        for box in self.ocr(*region):
            text = box.name.replace(',', '').replace('O', '0').replace('o', '0')
            if re.fullmatch(r'\d{1,5}', text):
                return int(text)
        return None

    def _selecting(self):
        return self._has(PROMPT, '需要计分')

    def _stable_dice(self):
        first = read_dice(self.next_frame())
        self.sleep(.15)
        second = read_dice(self.next_frame())
        same = [(d.value, d.selected) for d in first] == [(d.value, d.selected) for d in second]
        return second if first and same else None

    # ---- One manual run ----
    def run(self):
        # WWOneTimeTask.run resets the mouse and activates the window. Leave control with the player.
        self._reset_run()
        self.log_info(self.tr('Waiting for you to open the challenge page or enter a match. Click Stop to cancel.'))
        while not self._finished:
            if self.next_frame() is not None:
                waiting = not self._active_until
                self._step()
                if waiting and self._active_until:
                    self.log_info(self.tr('Playing Square Up'))
            if not self._finished:
                self.sleep(.4)

    def _step(self):
        """Handle one fresh frame. An idle frame is normal while waiting or between turns."""
        if self.in_team_and_world():
            if not self._in_match and not self._counted and time.time() - self._started_at < 20:
                return False
            played = self._in_match or self._counted or self._chain_until
            self._reset_match()
            self._in_match = False
            self._prepared, self._auto_started, self._known_effect = False, '', ''
            acted = self._chain_return()
            if played and not self._chain_until:
                self._finished = True
            return acted
        if self._result_until and time.time() >= self._result_until:
            self._finished = True
            return False
        # A modal can leave the underlying challenge or Roll controls visible.
        # Even a rejected or already confirmed page must block other actions.
        if self._has(RULES_TITLE, EMBLEM_TITLE):
            return self._intro_rules(emblem_page=True)
        # Other modes may use the same title, so look for the loadout button too
        if self._has(DETAILS, '挑战详情') and self._has((.02, .6, .18, .68), '装备调整'):
            if (self._in_match or self._counted) and not (self._replay or self._chain_until):
                self._finished = True
            if self._in_match:              # A rematch returns straight here without passing through the world
                self._in_match = self._prepared = False
            self._auto_started = ''
            self._reset_match()
            if self._finished:
                return False
            self._active_until = time.time() + 600
            return self._prepare()
        if self._chain_until and not self._active_until:
            acted = self._chain_return()
            self._finished = not self._chain_until
            return acted
        if self._counted and not self._replay:
            return self._close_result()
        if self._follow_guide() or self._close_effect() or self._close_tutorial():
            return True
        if read_dice(self.frame) and self._selecting():
            self._in_match, self._active_until = True, time.time() + 600
            return self._choose()
        self._skipped_hand = None
        roll = self._has(ROLL_BUTTON, '^投掷$')
        if roll and self._has((.84, .33, .97, .39), '查看方块'):
            now = time.time()
            self._in_match, self._active_until = True, now + 600
            if now - self._roll_seen > 3:   # The opponent had a turn in between; a short gap means the last click was lost
                self._turn += 1
            self._roll_seen = now
            if self._speed_up():
                return True
            self._turn_score, self._first_roll, self._combo = 0, True, False
            self._elixir_left, self._blazing = 4, False
            x, y = roll.center()
            self.click(x, y - round(.03 * self.height), after_sleep=.8)
            self._roll_seen = time.time()
            return True
        if time.time() < self._active_until:
            return self._close_result()
        if self._in_match:
            self._finished = True
        return False

    def _speed_up(self):
        """Click the speed button when it shows 1x; at most twice a match, to avoid toggling back and forth."""
        if not self.config.get('Switch to 2x Speed', True) or self._speed_clicks >= 2:
            return False
        button = self._has(SPEED, r'^1([.,]\d)?\s*[xX×]')
        if not button:
            return False
        self._speed_clicks += 1
        self.click(button, after_sleep=.5)
        return True

    def _close_effect(self):
        """Special effect shown at the start or on a new phase: remember its text and continue."""
        if time.time() > self._active_until or not self._effect_shown():
            return False
        self._effect = self._effect_text()
        self._enemy, self._enemy_max = None, 0      # A new phase starts with its own HP
        self._active_until = time.time() + 600
        self.log_info(self.tr('Special effect: {effect}').format(effect=self._effect))
        self.click(.5, .95, after_sleep=1)
        return True

    def _guided_row(self):
        frame = self.frame
        if not isinstance(frame, np.ndarray):
            return False
        h, w = frame.shape[:2]
        tip = frame[round(.215 * h):round(.27 * h), round(.29 * w):round(.71 * w), :3]
        if not tip.size or (tip.min(axis=2) > 225).mean() < .35:
            return False
        caption = (.25, .18, .75, .28)
        dice = guided_dice(frame)
        if not dice or not self._has((.84, .33, .97, .39), '查看方块'):
            return False
        if self._has(caption, r'(?i:[连联]击.*重投所有被置于场外的方块|combo.*reroll.*set aside)'):
            score = self._number(SCORE)
            if self._last_banner == 'combo' or not score:
                return False
            self._last_banner, self._combo, self._turn_score = 'combo', True, score
            x, y = (dice[2][0] + dice[3][0]) / 2, dice[2][1]
        elif self._has(caption, r'(?i:所有方块.*得分组合.*选取所有方块|all squares.*scoring.*select all)'):
            selected = sum(bool(raised) for _, _, raised in dice)
            if selected <= self._guided_selected or selected == len(dice):
                return False
            self._guided_selected = selected
            x, y = next((x, y) for x, y, raised in dice if not raised)
        else:
            return False
        self._in_match, self._active_until = True, time.time() + 600
        self.click(float(x), float(y), after_sleep=.5)
        return True

    def _follow_guide(self):
        if self._guided_row():
            return True
        point = guided_control(self.frame)
        if not point:
            return False
        x, y, banner = point
        if banner:
            # The overlay obscures both the selection prompt and View Squares.
            if (self._last_banner == 'bust' or
                    not self._has((.38, .4, .62, .55), r'(?i:^(空掷|Bust)$)') or
                    not self._has((.22, .06, .78, .175), r'(?i:投掷后没有任何.*得分的方块|no scoring squares)')):
                return False
            self._last_banner = 'bust'
        elif not (self._selecting() or self._has((.84, .33, .97, .39), '查看方块')):
            return False
        elif (x < .12 and y > .88) or (x > .82 and .44 < y < .48):
            page = 'curio' if x < .12 else 'curio_effect'
            if self._last_banner == page:
                return True  # Do not select dice through a lingering overlay.
            if page == 'curio':
                if not self._has((.02, .76, .32, .845), r'(?i:点击.*收藏品.*查看|(?:click|tap).*curio.*(?:view|check))'):
                    return False
            elif not self._has((.725, .32, .93, .38), '(?i:收藏品效果|curio effect)'):
                return False
            self._last_banner = page
        elif x < .12:
            if not self._has((.02, .025, .34, .105), '(?i:计分规则|得分组合|scoring rules|scoring combinations)'):
                return False
        elif .32 < y < .37:
            if not (self._has((.12, .11, .31, .20), '(?i:计分规则|scoring rules)') and
                    self._has((.03, .015, .41, .09), '(?i:得分组合|对应分数|scoring combinations|points)')):
                return False
        elif y < .26:
            if not self._has((0, .205, .49, .46), '(?i:置于场外|同被重投|set aside|not be rerolled)'):
                return False
        elif .67 < y < .72:
            if not (self._selecting() and self._has((.23, .57, .78, .655),
                                                   r'(?i:1点和5点.*单方块|1.*5.*single squares?)')):
                return False
        elif .77 < y < .81 and .48 < x < .52:
            caption = (.25, .575, .75, .7)
            if self._has(caption, r'(?i:空掷.*清除.*本回合.*分数|bust.*lose.*points)'):
                if self._last_banner == 'cleared' or self._number(SCORE) != 0:
                    return False
                self._last_banner = 'cleared'
            elif not (self._selecting() and self._has(caption, r'(?i:本回合总计获得的.*得分|total points.*turn)')):
                return False
        elif y > .8 and x > .76 and self._has((.44, .79, .76, .89), '(?i:点击结算|bank|end turn)'):
            if not self._selecting():
                return False
        elif not self._has((.05, y - .24, .98, y - .055), '(?i:点击|选取|重投|结算|click|select|reroll|bank)'):
            return False
        if y > .8 and x > .76 and self._has(ROLL_BUTTON, '^投掷$'):
            return False  # Use the normal Roll path, which resets the score and starts a new turn.
        if y > .8 and x < .76 and self._has((.25, .6, .92, .79), r'(?i:重投.*[连联]击|reroll.*combo)'):
            self._combo = True
            self._turn_score = self._number(SCORE) or self._turn_score
        self._in_match, self._active_until = True, time.time() + 600
        self._skipped_hand = None
        self.click(x, y, after_sleep=.8)
        return True

    def _close_tutorial(self):
        """The first rules overlay can precede any visible match controls."""
        if time.time() > self._active_until:
            return self._intro_rules(emblem_page=False)
        if self._has((.36, .9, .64, .96), '最后一页'):
            self.click(.758, .806, after_sleep=.6)
            return True
        button = self._has(RULES_CONFIRM, '^确?认$')
        if button and self._has(RULES_TITLE, '.'):     # Tutorial pages have a title in the top left
            self.click(button, after_sleep=.8)
            return True
        return False

    def _emblem_confirm(self):
        """Only accept the single-page explanation, never a loadout or purchase prompt."""
        if (self._intro_action or self._has((.36, .9, .64, .96), '最后一页') or
                self._has((.7, .77, .79, .84), r'^D\s*[>›]?$')):
            return None
        titles = self.ocr(*RULES_TITLE)
        controls = self.ocr(*RULES_CONFIRM)
        if (len(titles) != 1 or not re.fullmatch(EMBLEM_TITLE, titles[0].name) or
                len(controls) != 1 or controls[0].name not in ('确认', 'Confirm')):
            return None
        # The explanation may wrap across OCR lines. Exclude the title from the evidence.
        body = ''.join(box.name for box in self.ocr(.03, .36, .41, .76))
        if not (re.search(r'残[象像]徽记|TD\s*Emblem', body, re.I) and
                re.search(r'收藏品|Curio', body, re.I) and
                re.search(r'装备|equip', body, re.I)):
            return None
        if self._has((.03, .36, .97, .96), r'(?i:取消|购买|押注|消耗|支付|花费|下注|赌注|Cancel|Purchase|Wager|Spend|Pay|Buy)'):
            return None
        return controls[0]

    def _intro_rules(self, emblem_page=None):
        # Recognize each page independently so the task can attach mid-tutorial.
        # Never repeat an action on a frozen page or infer a win from the example.
        if self._intro_action == 'confirm':
            return False
        title, body = RULES_TITLE, (.03, .36, .41, .53)
        if emblem_page is None:
            emblem_page = self._has(title, EMBLEM_TITLE)
        if emblem_page:
            button, action = self._emblem_confirm(), 'confirm'
        elif self._has((.36, .9, .64, .96), '最后一页'):
            if (self._intro_action or not self._has(title, r'(?i:^(基本规则|Basic Rules)$)') or
                    not self._has(body, r'(?i:投掷方块.*得分组合|roll.*squares?.*scoring hands?)') or
                    self._has(RULES_CONFIRM, '^确?认$')):
                return False
            button = self._has((.7, .77, .79, .84), r'^D\s*[>›]?$')
            action = 'next'
        else:
            button = self._has(RULES_CONFIRM, '^确?认$')
            if not button:
                return False
            if self._has(title, r'(?i:^(空掷与[连联]击|Bust and Combo)$)'):
                if not (self._has(body, r'(?i:投掷结果.*不包含.*得分组合|roll.*no scoring hands?)') and
                        self._has(body, r'(?i:未选取的方块数量为0.*[连联]击|no unselected squares.*combo)')):
                    return False
            elif not (self._has(title, r'(?i:^(伤害与胜利|Damage and Victory)$)') and
                      self._has(body, r'(?i:每回合结算.*本回合获得分数等量的伤害|damage.*points.*turn)')):
                return False
            action = 'confirm'
        if not button:
            return False
        self._intro_action = action
        self.click(button, after_sleep=.8)
        return True

    def _close_result(self):
        close = (self.config.get('Close Results Screen') or self.config.get(ROW) and self._auto_started in ('困难', '对决')
                 or self._facing_boss and self._chain_next())
        button = None
        if self._has((.62, .34, .8, .4), '得分统计'):
            health = self._number((.55, .46, .64, .51))
            won = self._has((.66, .7, .85, .79), '^下一步$')
            again = self._has((.62, .73, .78, .8), '^再次挑战$')
            if won or again:
                self._result_until = self._result_until or time.time() + 20
            if not self._counted and (won or again and not health):
                self._counted = True        # Count once per match, but keep clicking if the button did not respond
                self._replay = self._chain_result(bool(won), self._auto_started)
            button = won or (again if self._replay else None)
            if self._counted and (not close or (again and not button)):
                self._finished = True
                return False
        elif self._has((.42, .5, .6, .68), '获胜奖励') or self._has((.78, .84, .94, .92), '下一个对手'):
            button = self._has((.64, .84, .94, .92), '^确定$')      # The button moves right when the Fate Level goes up
            if button:
                self._finished = not self._chain_until
                if not close:
                    return False
        if not button:
            return False
        self._active_until = time.time() + 600
        self.click(button, after_sleep=1.2)
        return True

    # ---- Choosing dice ----
    def _rules(self):
        emblem = self._wanted_emblem()
        if self.config.get('Auto Loadout') and self.config.get('_auto_emblem') or self._facing_boss and self._chain_next():
            # If the wanted emblem is locked, Emblem of Fate is equipped instead
            emblem = (self.config.get('_auto_emblem') or ['', emblem])[1]
        if re.search(both('无视我方装备的.{0,2}残象徽记'), self._current_effect()):
            emblem = ''
        rules = {
            'size': self._size, 'kill_bonus': 500,
            **emblem_rules(emblem, int(self.config.get('Emblem Level') or 1))}
        if emblem == '灵药徽记' and self._elixir_left > 0 and self._elixir:
            rules.update(free=self._elixir, free_damage=100)
        if emblem == '热焰徽记':
            # Blazing State: each roll adds 20x its sum and all points gain 20%; otherwise an extra roll builds up energy
            rules.update({'scale': 1.2, 'roll_gain': 84} if self._blazing else {'roll_worth': 80})
        rules.update(parse_effect(self._current_effect()))
        limit = rules.pop('turn_limit', 0)
        rules.pop('hit_cap', None)
        if boost := rules.pop('single_boost', None):
            single, other = boost           # Scale every hand like the other hands, then raise the single dice to make up for it
            rules['scale'] = rules.get('scale', 1) * other
            rules['one'], rules['five'] = (rules.get(name, base) * single / other for name, base in (('one', 100), ('five', 50)))
        rules.pop('lose_below', None)
        if own := self._own_left():         # If the cost would defeat us, take fewer points instead
            for name in ('bust_cost', 'group_cost', 'one_cost'):
                if rules.get(name, 0) >= own:
                    rules[name] = DEADLY
            rules['keep_cost'] = tuple(DEADLY if c >= own else c for c in rules.get('keep_cost', (0,) * 9))
        last_turn = bool(limit) and self._turn >= limit
        if last_turn:                       # The match is lost anyway without a kill, so a bust costs nothing more
            rules['bust_cost'] = 0
        return Rules(**rules, all_in=last_turn or self._in_danger())

    def _track_hits(self):
        """At the start of our turn, record the damage of the opponent's last turn. Strength varies a lot by difficulty,
        so measure it."""
        turn, own = self._hit_seen or (None, None)
        if self._own is None or turn == self._turn:
            return
        if own is not None:
            passed = max(1, self._turn - turn)      # HP cannot be read on turns that bust at once, so spread the damage evenly
            self._hits += [max(0, own - self._own) / passed] * passed
        self._hit_seen = self._turn, self._own

    def _current_effect(self):
        """The special effect shown in the match, or the one read before starting it if that was missed."""
        return self._effect or (self._known_effect if self._auto_started else '')

    def _own_left(self):
        """HP we can still lose; some opponents win as soon as ours falls below a share of the maximum."""
        if not self._own:
            return 0
        return max(1, self._own - self._own_max * parse_effect(self._current_effect()).get('lose_below', 0))

    def _in_danger(self):
        """One more hit would probably lose the match and the opponent is weak too: try to finish it now, as small gains
        are useless."""
        return bool(self._own_left() and self._enemy and self._enemy <= GAMBLE and len(self._hits) >= 2
                    and self._own_left() <= statistics.median(self._hits))

    def _policy(self, target):
        rules, cap = self._rules(), parse_effect(self._current_effect()).get('hit_cap')
        limit = round(self._enemy_max * cap) if cap else 0
        # Points above the cap deal no damage, so they cannot defeat the opponent either
        if target and limit and limit < target:
            target, rules = limit, replace(rules, kill_bonus=0)
        key = target, rules
        if key not in self._policies:
            self._policies[key] = Policy(target, rules=rules)
        return self._policies[key]

    def _pause(self, values, message):
        """Notify once when a hand cannot be handled, and leave it to the player."""
        if self._skipped_hand != values:
            self._skipped_hand = values
            self.screenshot('square_up_pause')
            self.log_warning(self.tr('{problem}. Please play this hand yourself.').format(problem=message), notify=True)
        return False

    def _select(self, values, wanted):
        for _ in range(10):                 # Clicks are sometimes lost, so check several times
            dice = self._stable_dice()
            if not dice or [d.value for d in dice] != values:
                if guided_control(self.frame):
                    return False
                self.sleep(.2)
                continue
            wrong = [d for i, d in enumerate(dice) if d.selected != (i in wanted)]
            if not wrong:
                return True
            for die in wrong:
                self.click(die.x, die.y, after_sleep=.15)
            self.sleep(.25)
        return False

    def _new_score(self, before):
        """Score shown after selecting, including bonuses from dice and curios. Waits until it rises and settles; None if
        unreadable."""
        last = None
        for _ in range(8):
            self.sleep(.15)
            self.next_frame()
            shown = self._number(SCORE)
            if shown is not None and shown > before and shown == last:
                return shown
            last = shown
        return None

    def _probe(self, values):
        """Try one die of each value and return the first one the game accepts, or an empty list."""
        for index in dict((v, i) for i, v in enumerate(values)).values():
            if self._select(values, {index}):
                self.sleep(.2)
                dice = self._stable_dice()
                if dice and [d.value for d in dice] == values and dice[index].scoring:
                    return [index]
        self._select(values, set())
        return []

    def _choose(self):
        dice = self._stable_dice()
        if not dice:
            return False
        values = [d.value for d in dice]
        if self._skipped_hand == values:
            return False
        if self._first_roll or len(values) > self._size:
            self._size, self._first_roll = max(6, len(values)), False
        # With dice already selected, the score shown includes them, so use the one from the previous hand
        shown = None if any(d.selected for d in dice) else self._number(SCORE)
        before = self._turn_score if shown is None else shown
        self._enemy = self._number(ENEMY_HP) or self._enemy
        own = self._number(OWN_HP)
        self._enemy_max = max(self._enemy_max, self._enemy or 0)
        if own is not None and own <= MAX_HP:       # Keep the last value if it is unreadable
            self._own, self._own_max = own, max(self._own_max, own)
            self._track_hits()
        self._elixir = read_elixir(self.frame)
        if self._wanted_emblem() == '热焰徽记' and self._has(ENERGY, '^7.?7$'):
            self._blazing = True            # Until the end of this turn
        policy = self._policy(self._enemy)
        if self._combo and policy.after:    # A Combo was already triggered this turn, so the opponent can be defeated
            policy = policy.after
        choice = policy.choose(values, before)
        if choice is None:                  # An emblem or a die's effect may allow them, so try them one by one
            kept, expected = self._probe(values), before
            if not kept:
                return self._pause(values, self.tr(
                    'No way to score {dice}; an emblem or the opponent may have changed the rules').format(dice=values))
        else:
            kept, _, expected = choice
        if not self._select(values, set(kept)):
            if self._follow_guide():
                return True
            return self._pause(values, self.tr('Could not select {dice}').format(dice=[values[i] for i in kept]))
        total = self._new_score(before) or expected
        # Selecting the last die can reveal a mandatory tutorial reroll even
        # when banking would already defeat the opponent.
        if self._follow_guide():
            return True
        left = (len(values) - len(kept)) or self._size
        full = len(kept) == len(values)
        again = policy.should_reroll(len(kept), len(values), total)
        self._combo = self._combo or full and again
        self._elixir_left -= sum(values[i] == self._elixir for i in kept)
        action = self.tr('reroll {count}').format(count=left) if again else self.tr('bank')
        self.log_info(self.tr('Opponent {health} | {dice} keep {kept} | {before}→{total} | {action}').format(
            health=self._enemy, dice=values, kept=[values[i] for i in kept], before=before, total=total, action=action))
        self._turn_score = total if again else 0
        for _ in range(3):
            self.click(*(REROLL if again else END))
            if self.wait_until(lambda: not self._selecting(), time_out=2):
                return True
        return self._pause(values, self.tr('The button did not respond'))
