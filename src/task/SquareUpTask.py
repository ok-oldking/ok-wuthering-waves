import re
import time
from dataclasses import replace

from ok import TriggerTask
from src.task.BaseWWTask import BaseWWTask
from src.task.square_up.chain import ChainMixin
from src.task.square_up.effects import parse_effect
from src.task.square_up.emblems import DEFAULT, EMBLEMS, emblem_rules
from src.task.square_up.setup import DETAILS, DIFFICULTIES, SetupMixin
from src.task.square_up.strategy import Policy, Rules
from src.task.square_up.vision import read_dice, read_elixir

ROLL_BUTTON, PROMPT = (.72, .78, .88, .92), (.4, .19, .6, .26)
REROLL, END = (.704, .84), (.814, .84)
SCORE, ENEMY_HP, OWN_HP = (.42, .72, .58, .84), (.69, .24, .8, .31), (.24, .84, .33, .9)
ENERGY = (.085, .84, .12, .885)   # 热焰徽记下方的能量，如 3/7
SPEED = (.77, .03, .865, .09)     # 右上角的倍速按钮
DEADLY = 10 ** 6         # 会把自己打死的代价


class SquareUpTask(SetupMixin, ChainMixin, TriggerTask, BaseWWTask):
    """方块对决·命运博弈：走到对手面前打开挑战详情，自动配装、选难度并打完整局。"""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.name = '🎲 方块对决·命运博弈'
        self.description = '走到对手面前打开「挑战详情」，自动配装、按所选难度开始并打完。仅支持简体中文。'
        self.trigger_interval = .4
        self.supported_languages = ['zh_CN']
        self.default_config.update({
            '_enabled': False, '挑战难度': '简单', '自动配装': True, '徽记': DEFAULT, '徽记等级': 1,
            '曼弗雷德徽记连打': False, '自动关闭结算界面': True, '自动加速': True,
            '_自动徽记': [], '_自动方案': [], '_自动方案编号': '', '_自动收藏品': [], '_已解锁': [], '_已解锁收藏品': [], '_已完成徽记': []})
        self.config_type['徽记'] = {'type': 'drop_down', 'options': list(EMBLEMS)}
        self.config_type['挑战难度'] = {'type': 'drop_down', 'options': ['手动开始', *DIFFICULTIES]}
        self.config_description.update({
            '挑战难度': '打开挑战详情后自动选择并开始；「对决」每次要支付旧瓶盖，输了不退。排位对手没有难度，会直接开始',
            '自动加速': '对局是 1 倍速时自动切到 2 倍速',
            '自动配装': '按对手的规则，用已解锁的方块配一套。会新建一套方案，不改你自己的方案；开启时请不要在游戏里切换方案',
            '徽记': '自动配装时使用的徽记，没解锁则用命运徽记；自己配装时请选成你装备的那个',
            '曼弗雷德徽记连打': '依次带六个徽记各击败他一次。打开后走到他面前打开挑战详情，之后全自动，打完自动关闭',
            '徽记等级': '自动配装时会自动填写；自己配装时填徽记的等级（1-3）',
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
        boxes = self.ocr(*region, match=re.compile(pattern))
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
        if time.time() < self._active_until and self.config.get('自动关闭结算界面'):
            return self._close_result()
        return False

    def _speed_up(self):
        """1 倍速时点一下倍速按钮；每局最多试两次，免得来回切换。"""
        if not self.config.get('自动加速', True) or self._speed_clicks >= 2:
            return False
        button = self._has(SPEED, r'^1([.,]\d)?\s*[xX×]')
        if not button:
            return False
        self._speed_clicks += 1
        self.click(button, after_sleep=.5)
        return True

    def _close_effect(self):
        """开局或换阶段时弹出的特殊效果说明：记下原文，点击继续。"""
        if not self._has((.42, .02, .58, .1), '特殊效果') or not self._has((.4, .88, .6, .96), '继续'):
            return False
        lines = sorted(self.ocr(.2, .69, .8, .86), key=lambda box: (round(box.y / self.height / .03), box.x))
        self._effect = ''.join(box.name for box in lines)
        self._active_until = time.time() + 600
        self.log_info(f'特殊效果：{self._effect}')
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
        if self.config.get('自动配装') and self.config.get('_自动徽记') or self._facing_boss and self._chain_next():
            emblem = (self.config.get('_自动徽记') or ['', emblem])[1]    # 想用的没解锁时，实际装的是命运徽记
        if re.search('无视我方装备的.{0,2}残象徽记', self._effect):
            emblem = ''
        rules = {
            'size': self._size, 'kill_bonus': 500,
            **emblem_rules(emblem, int(self.config.get('徽记等级') or 1))}
        if emblem == '灵药徽记' and self._elixir_left > 0 and self._elixir:
            rules.update(free=self._elixir, free_damage=100)
        if emblem == '热焰徽记':
            # 炽炎状态：每次投掷加点数总和×20，所有分数再加 20%；平时多掷一次能攒能量
            rules.update({'scale': 1.2, 'roll_gain': 84} if self._blazing else {'roll_worth': 80})
        rules.update(parse_effect(self._effect))
        limit = rules.pop('turn_limit', 0)
        rules.pop('hit_cap', None)
        if self._own:                       # 代价够把自己打死时，宁可少拿分也不选
            for name in ('bust_cost', 'group_cost', 'one_cost'):
                if rules.get(name, 0) >= self._own:
                    rules[name] = DEADLY
            rules['keep_cost'] = tuple(DEADLY if c >= self._own else c for c in rules.get('keep_cost', (0,) * 9))
        return Rules(**rules, all_in=bool(limit) and self._turn >= limit)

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
            self.log_warning(f'{message}，这一手请手动操作。', notify=True)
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
                return self._pause(values, f'按当前规则 {values} 不能得分，可能是徽记或对手改变了规则')
        else:
            kept, _, expected = choice
        if not self._select(values, set(kept)):
            return self._pause(values, f'没能选中 {[values[i] for i in kept]}')
        total = self._new_score(before) or expected
        left = (len(values) - len(kept)) or self._size
        full = len(kept) == len(values)
        again = policy.should_reroll(len(kept), len(values), total)
        self._combo = self._combo or full and again
        self._elixir_left -= sum(values[i] == self._elixir for i in kept)
        self.log_info(f'对手 {self._enemy}｜{values} 保留 {[values[i] for i in kept]}｜{before}→{total}｜'
                      f'{f"重投 {left} 个" if again else "结算"}')
        self._turn_score = total if again else 0
        for _ in range(3):
            self.click(*(REROLL if again else END))
            if self.wait_until(lambda: not self._selecting(), time_out=2):
                return True
        return self._pause(values, '按钮没有反应')
