import re
import statistics
import time
from dataclasses import replace

from ok import TriggerTask
from src.task.BaseWWTask import BaseWWTask
from src.task.square_up.chain import ROW, ChainMixin
from src.task.square_up.effects import parse_effect
from src.task.square_up.emblems import DEFAULT, EMBLEMS, emblem_rules
from src.task.square_up.setup import DETAILS, DIFFICULTIES, MANUAL, SetupMixin
from src.task.square_up.strategy import Policy, Rules
from src.task.square_up.texts import both
from src.task.square_up.vision import read_dice, read_elixir

ROLL_BUTTON, PROMPT = (.72, .78, .88, .92), (.34, .19, .66, .26)
REROLL, END = (.704, .84), (.814, .84)
SCORE, ENEMY_HP, OWN_HP = (.42, .72, .58, .84), (.69, .24, .8, .31), (.24, .84, .33, .9)
ENERGY = (.085, .84, .12, .885)   # 热焰徽记下方的能量，如 3/7
SPEED = (.77, .03, .865, .09)     # 右上角的倍速按钮
DEADLY = 10 ** 6         # 会把自己打死的代价
GAMBLE = 3000            # 快被打死时，对手血量在这以下才值得赌一把打死他


class SquareUpTask(SetupMixin, ChainMixin, TriggerTask, BaseWWTask):
    """方块对决·命运博弈：走到对手面前打开挑战详情，自动配装、选难度并打完整局。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = '🎲 Square Up: Game of Fate'
        self.description = ('Walk up to an opponent and open the challenge page. The task equips a loadout, starts the match '
                            'and plays it to the end. For game clients in Simplified Chinese or English.')
        self.trigger_interval = .4
        self.supported_languages = ['zh_CN', 'en_US']
        self.default_config.update({
            '_enabled': False, 'Difficulty': 'Easy', 'Auto Loadout': True, 'Emblem': EMBLEMS[DEFAULT], 'Emblem Level': 1,
            ROW: False, 'Duel Wager': 'Minimum', 'Manfred Emblem Chain': False, 'Close Results Screen': True, 'Switch to 2x Speed': True,
            '_auto_emblem': [], '_auto_build': [], '_auto_slot': '', '_auto_curios': [], '_owned_dice': [], '_owned_curios': [],
            '_chain_done': [], '_duels_won': []})
        self.config_type['Emblem'] = {'type': 'drop_down', 'options': list(EMBLEMS.values())}
        self.config_type['Duel Wager'] = {'type': 'drop_down', 'options': ['Minimum', 'Maximum']}
        self.config_type['Difficulty'] = {'type': 'drop_down', 'options': [MANUAL, *DIFFICULTIES]}
        self.config_description.update({
            'Difficulty': 'Selected and started once the challenge page is open. '
                          'Ranked opponents have no difficulty and are started directly. '
                          'For Duels, use Hard then Duel or choose Manual Start.',
            ROW: 'Beat the opponent on Hard, then come back and beat them in a Duel, skipping what is already won. '
                 'Opponents without Hard go straight to a Duel. Hard is retried after a loss, a Duel is not. '
                 'Difficulty is ignored while this is on.',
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
        self._details_seen = self._details_since = 0
        self._prepared = self._facing_boss = self._in_match = False
        self._auto_started = ''     # 本任务用哪个难度（或排位）开始了这一局；玩家自己开始的则为空
        self._reset_chain()
        self._reset_match()

    def _reset_match(self):
        self._active_until = 0      # 最近在对局中；只有这时才会点结算界面
        self._turn_score, self._enemy, self._skipped_hand = 0, None, None
        self._effect = ''           # 对手的特殊效果原文
        self._turn = 0              # 我方第几回合
        self._own = None            # 我方剩余血量
        self._hits, self._hit_seen = [], None      # 对手每回合打掉我方多少血；上一回合时的 (回合, 血量)
        self._combo = False         # 本回合是否触发过连击
        self._blazing = False       # 热焰徽记：是否在炽炎状态
        self._elixir, self._elixir_left = 0, 4      # 灵药点数，以及本回合还能触发几次
        self._counted = False       # 这局的胜负已经记过
        self._replay = False        # 输了，要点再次挑战
        self._roll_seen = 0         # 上次看到投掷按钮的时间
        self._speed_clicks = 0      # 本局点过几次倍速
        self._enemy_max = 0         # 见过的对手最高血量
        self._size, self._first_roll = 6, False   # 有的对手会让双方多一个方块

    # ---- 读取画面 ----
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

    # ---- 触发 ----
    def run(self):
        if self.in_team_and_world():
            self._reset_match()
            self._prepared = False
            return self._chain_return()
        if self._has(DETAILS, '挑战详情'):
            if self._in_match:              # 再次挑战会直接回到这里，不经过大世界
                self._in_match = self._prepared = False
            self._auto_started = ''
            self._reset_match()
            self._active_until = time.time() + 600
            return self._prepare()
        if self._chain_until and not self._active_until and self._chain_return():
            return True
        if self._close_effect() or self._close_tutorial():
            return True
        if read_dice(self.frame) and self._selecting():
            self._in_match, self._active_until = True, time.time() + 600
            return self._choose()
        self._skipped_hand = None
        roll = self._has(ROLL_BUTTON, '^投掷$')
        if roll and self._has((.84, .33, .97, .39), '查看方块'):
            now = time.time()
            self._in_match, self._active_until = True, now + 600
            if now - self._roll_seen > 3:   # 中间隔了对手的回合；只隔一会儿是上次没点上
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
        if time.time() < self._active_until and self.config.get('Close Results Screen'):
            return self._close_result()
        return False

    def _speed_up(self):
        """1 倍速时点一下倍速按钮；每局最多试两次，免得来回切换。"""
        if not self.config.get('Switch to 2x Speed', True) or self._speed_clicks >= 2:
            return False
        button = self._has(SPEED, r'^1([.,]\d)?\s*[xX×]')
        if not button:
            return False
        self._speed_clicks += 1
        self.click(button, after_sleep=.5)
        return True

    def _close_effect(self):
        """开局或换阶段时弹出的特殊效果说明：记下原文，点击继续。"""
        if not self._effect_shown():
            return False
        self._effect = self._effect_text()
        self._active_until = time.time() + 600
        self.log_info(self.tr('Special effect: {effect}').format(effect=self._effect))
        self.click(.5, .95, after_sleep=1)
        return True

    def _close_tutorial(self):
        """首次遇到新机制时的教学页：翻到最后一页再关闭。只在对局中处理，不碰别的玩法的教程。"""
        if time.time() > self._active_until:
            return False
        if self._has((.36, .9, .64, .96), '最后一页'):
            self.click(.758, .806, after_sleep=.6)
            return True
        button = self._has((.44, .88, .56, .95), '^确?认$')
        if button and self._has((.06, .28, .32, .36), '.'):     # 教学页左上有标题
            self.click(button, after_sleep=.8)
            return True
        return False

    def _close_result(self):
        button = None
        if self._has((.62, .34, .8, .4), '得分统计'):
            health = self._number((.55, .46, .64, .51))
            won = self._has((.66, .7, .85, .79), '^下一步$')
            again = self._has((.62, .73, .78, .8), '^再次挑战$')
            if not self._counted and (won or again and not health):
                self._counted = True        # 每局只记一次，但按钮没点上时会接着点
                self._replay = self._chain_result(bool(won), self._auto_started)
            button = won or (again if self._replay else None)
        elif self._has((.42, .5, .6, .68), '获胜奖励') or self._has((.78, .84, .94, .92), '下一个对手'):
            button = self._has((.64, .84, .94, .92), '^确定$')      # 升级命运等级时按钮靠右
        if not button:
            return False
        self._active_until = time.time() + 600
        self.click(button, after_sleep=1.2)
        return True

    # ---- 选方块 ----
    def _rules(self):
        emblem = self._wanted_emblem()
        if self.config.get('Auto Loadout') and self.config.get('_auto_emblem') or self._facing_boss and self._chain_next():
            emblem = (self.config.get('_auto_emblem') or ['', emblem])[1]    # 想用的没解锁时，实际装的是命运徽记
        if re.search(both('无视我方装备的.{0,2}残象徽记'), self._effect):
            emblem = ''
        rules = {
            'size': self._size, 'kill_bonus': 500,
            **emblem_rules(emblem, int(self.config.get('Emblem Level') or 1))}
        if emblem == '灵药徽记' and self._elixir_left > 0 and self._elixir:
            rules.update(free=self._elixir, free_damage=100)
        if emblem == '热焰徽记':
            # 炽炎状态：每次投掷加点数总和×20，所有分数再加 20%；平时多掷一次能攒能量
            rules.update({'scale': 1.2, 'roll_gain': 84} if self._blazing else {'roll_worth': 80})
        rules.update(parse_effect(self._effect))
        limit = rules.pop('turn_limit', 0)
        rules.pop('hit_cap', None)
        if boost := rules.pop('single_boost', None):
            single, other = boost           # 所有组合先按其他组合的倍率算，单方块再补回来
            rules['scale'] = rules.get('scale', 1) * other
            rules['one'], rules['five'] = (rules.get(name, base) * single / other for name, base in (('one', 100), ('five', 50)))
        if self._own:                       # 代价够把自己打死时，宁可少拿分也不选
            for name in ('bust_cost', 'group_cost', 'one_cost'):
                if rules.get(name, 0) >= self._own:
                    rules[name] = DEADLY
            rules['keep_cost'] = tuple(DEADLY if c >= self._own else c for c in rules.get('keep_cost', (0,) * 9))
        return Rules(**rules, all_in=bool(limit) and self._turn >= limit or self._in_danger())

    def _track_hits(self):
        """每回合开始时记下对手上回合造成的伤害。不同难度的对手强弱差很多，按实际挨的打估计最准。"""
        turn, own = self._hit_seen or (None, None)
        if self._own is None or turn == self._turn:
            return
        if own is not None:
            passed = max(1, self._turn - turn)      # 中间空掷的回合读不到血量，平均分摊
            self._hits += [max(0, own - self._own) / passed] * passed
        self._hit_seen = self._turn, self._own

    def _in_danger(self):
        """再挨一下多半就输了，而对手也快不行了：这回合要尽量直接打死他，攒小分没有意义。"""
        return bool(self._own and self._enemy and self._enemy <= GAMBLE and len(self._hits) >= 2
                    and self._own <= statistics.median(self._hits))

    def _policy(self, target):
        rules, cap = self._rules(), parse_effect(self._effect).get('hit_cap')
        limit = round(self._enemy_max * cap) if cap else 0
        if target and limit and limit < target:     # 超过上限的分数不会造成伤害，也打不死
            target, rules = limit, replace(rules, kill_bonus=0)
        key = target, rules
        if key not in self._policies:
            self._policies[key] = Policy(target, rules=rules)
        return self._policies[key]

    def _pause(self, values, message):
        """处理不了时只提示一次，把这一手留给玩家。"""
        if self._skipped_hand != values:
            self._skipped_hand = values
            self.screenshot('square_up_pause')
            self.log_warning(self.tr('{problem}. Please play this hand yourself.').format(problem=message), notify=True)
        return False

    def _select(self, values, wanted):
        for _ in range(10):                 # 点击偶尔会丢，多核对几次
            dice = self._stable_dice()
            if not dice or [d.value for d in dice] != values:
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
        """选中后屏幕上的分数，已包含方块和收藏品的加成；等它上涨并稳定，读不到则返回 None。"""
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
        """每种点数点一个试试，返回第一个游戏认可的；都不行则返回空。"""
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
        # 已经有选中的方块时，屏幕上的分数包含了它们，只能用上一手记下的
        shown = None if any(d.selected for d in dice) else self._number(SCORE)
        before = self._turn_score if shown is None else shown
        self._enemy = self._number(ENEMY_HP) or self._enemy
        self._own = self._number(OWN_HP)
        self._enemy_max = max(self._enemy_max, self._enemy or 0)
        self._track_hits()
        self._elixir = read_elixir(self.frame)
        if self._wanted_emblem() == '热焰徽记' and self._has(ENERGY, '^7.?7$'):
            self._blazing = True            # 直到这回合结束
        policy = self._policy(self._enemy)
        if self._combo and policy.after:    # 本回合已经连击过，可以打死了
            policy = policy.after
        choice = policy.choose(values, before)
        if choice is None:                  # 徽记或方块的特殊效果让它们能选，逐个试出来
            kept, expected = self._probe(values), before
            if not kept:
                return self._pause(values, self.tr(
                    'No way to score {dice}; an emblem or the opponent may have changed the rules').format(dice=values))
        else:
            kept, _, expected = choice
        if not self._select(values, set(kept)):
            return self._pause(values, self.tr('Could not select {dice}').format(dice=[values[i] for i in kept]))
        total = self._new_score(before) or expected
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
