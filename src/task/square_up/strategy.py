"""方块对决·命运博弈：计分与出牌策略（纯计算，不依赖 ok-ww）。

规则：掷 6 个方块，每次至少保留一组能得分的，剩下的可以继续掷；
掷出的方块完全不能得分则爆掉，本回合分数清零；6 个全部保留（连击）后可重新掷 6 个。
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import combinations, combinations_with_replacement
from math import factorial

import numpy as np

FACES = range(1, 7)
STEP = 25
COMBO_TURN = 1200        # 触发连击的回合大约能打多少分
STRAIGHTS = (
    ((1, 1, 1, 1, 1, 1), 1500),
    ((0, 1, 1, 1, 1, 1), 750),
    ((1, 1, 1, 1, 1, 0), 500),
)


@dataclass(frozen=True)
class Rules:
    """徽记、收藏品和对手环境对规则的影响，默认是基础规则。"""
    one: int = 100                 # 单独的 1
    five: int = 50                 # 单独的 5
    big: float = 1.0               # 4 个及以上方块组成的组合的倍率
    groups: bool = True            # 同点、三对是否得分
    pairs: tuple = ()              # 一对 1～6 的分数，空表示对子不得分
    pairs_bonus: float = 1.        # 一次选两对及以上时的倍率
    only_pairs: int = 0            # 选的全是对子时的额外得分
    straights: tuple = STRAIGHTS
    free: int = 0                  # 灵药点数：可以单独选取，但不得分
    free_damage: int = 0           # 每选取一个灵药点数直接造成的伤害
    scale: float = 1.              # 所有组合得分的倍率
    roll_gain: int = 0             # 每掷一个方块平均直接得到的分数（炽炎状态）
    roll_worth: int = 0            # 每次成功投掷的额外价值，如积攒能量，不计入分数
    combo: int = 0                 # 每次连击的额外得分
    min_keep: int = 1              # 每次至少保留的个数，做不到就算爆掉
    max_keep: int = 8
    size: int = 6                  # 每次重新投掷全部方块时的个数
    keep_cost: tuple = (0,) * 9    # 保留 n 个时的代价（按自己损失的血量折算）
    group_cost: int = 0            # 选取同点、三对时自己损失的血量
    one_cost: int = 0              # 每掷出一个 1 时自己损失的血量
    bust_cost: int = 0             # 空掷时自己额外损失的血量
    end_floor: int = 0             # 结算时低于这个分数则清零
    end_bonus: tuple = (0, 0)      # 结算时低于 [0] 分则加 [1] 分
    reroll_tax: float = 0.         # 每次重投平均损失已有分数的比例
    kill_bonus: int = 0            # 打死对手能少挨一回合，折算成的分数
    no_combo_keep: float = 1.      # 本回合没连击过时，结算只能拿到的比例
    combo_to_kill: bool = False    # 本回合触发过连击才能打死对手
    all_in: bool = False           # 本回合打不死对手就输了
    faces: tuple = (1, 2, 3, 4, 5, 6)  # 每个面实际算作几点


BASE = Rules()


def _counts(dice):
    c = Counter(dice)
    return tuple(c[f] for f in FACES)


@lru_cache(maxsize=None)
def score_counts(counts, rules=BASE):
    """这些方块全部保留时的最高分；只要有一个不能参与得分就返回 None。"""
    if not any(counts):
        return 0
    best = None

    def take(used, points):
        nonlocal best
        rest = score_counts(tuple(a - b for a, b in zip(counts, used)), rules)
        if rest is not None and (best is None or rest + points > best):
            best = rest + points

    for pattern, points in rules.straights:
        if all(a >= b for a, b in zip(counts, pattern)):
            take(pattern, points * (rules.big if sum(pattern) > 3 else 1))
    paired = [i for i, n in enumerate(counts) if n >= 2] if rules.groups else []
    for chosen in combinations(paired, 3):
        take(tuple(2 * (i in chosen) for i in range(6)), 1000 * rules.big)
    for i, n in enumerate(counts):
        unit = tuple(int(j == i) for j in range(6))
        triple = 1000 if i == 0 else (i + 1) * 100
        if n >= 2 and rules.pairs:
            take(tuple(2 * u for u in unit), rules.pairs[i])
        for k in range(3, min(n, 6) + 1) if rules.groups else ():
            take(tuple(k * u for u in unit), triple * (1, 2, 4, 8)[k - 3] * (rules.big if k > 3 else 1))
        if n and i in (0, 4):
            take(unit, rules.one if i == 0 else rules.five)
        if n and i == rules.free - 1:
            take(unit, 0)
    return best


def score(dice, rules=BASE):
    counts = _counts(dice)
    points = score_counts(counts, rules)
    if rules.pairs and points is not None and all(n % 2 == 0 for n in counts):
        total = sum(n // 2 * p for n, p in zip(counts, rules.pairs))
        points = max(points, total * (rules.pairs_bonus if sum(counts) >= 4 else 1) + rules.only_pairs)
    return None if points is None else round(points * rules.scale)


@lru_cache(maxsize=None)
def best_keeps(roll, rules=BASE):
    """排好序的一次投掷 -> ((保留个数, 分数, 保留的点数, 代价), ...)，每种个数和代价只留最高分。"""
    best = {}
    for bits in range(1, 1 << len(roll)):
        kept = tuple(d for i, d in enumerate(roll) if bits >> i & 1)
        if not rules.min_keep <= len(kept) <= rules.max_keep:
            continue
        points = score(kept, rules)
        if points is None:
            continue
        repeats = Counter(kept).values()
        grouped = max(repeats) >= (2 if rules.pairs else 3) or sorted(repeats) == [2, 2, 2]
        key = len(kept), (rules.keep_cost[len(kept)] + (rules.group_cost if grouped else 0)
                          - rules.free_damage * kept.count(rules.free))
        if key not in best or points > best[key][0]:
            best[key] = (points, kept)
    return tuple((k, p, kept, cost) for (k, cost), (p, kept) in sorted(best.items()))


@lru_cache(maxsize=None)
def _outcomes(n, rules=BASE):
    """n 个方块的所有结果，按 (个数, 分数) 选项合并：((选项, 概率), ...)，选项为 (个数, 分数, 代价)。"""
    merged = Counter()
    for roll in combinations_with_replacement(FACES, n):
        ways = factorial(n)
        for c in Counter(roll).values():
            ways //= factorial(c)
        shown = tuple(sorted(rules.faces[f - 1] for f in roll))
        merged[tuple((k, p, c) for k, p, _, c in best_keeps(shown, rules))] += ways
    return tuple((options, ways / 6 ** n) for options, ways in merged.items())


def bust_rate(n, rules=BASE):
    return sum(p for options, p in _outcomes(n, rules) if not options)


class Policy:
    """最大化本回合的期望有效伤害；target 为对手剩余血量，超出部分不计。"""

    def __init__(self, target=None, cap=30000, rules=BASE):
        self.target, self.rules = target, rules
        size = rules.size
        # 连击前后规则不同的对手：连击之后按普通规则打
        needs_combo = target and (rules.combo_to_kill or rules.no_combo_keep < 1)
        self.after = Policy(target, cap, replace(rules, combo_to_kill=False, no_combo_keep=1.)) if needs_combo else None
        limit = cap if target is None else min(cap, max(target, rules.end_floor, rules.end_bonus[0]))
        self.top = -(-limit // STEP)
        # reroll[n][a]：已有 a*STEP 分、还剩 n 个方块时继续掷的期望；末尾一格代表“已超过上限”
        self.reroll = np.zeros((size + 1, self.top + 1))
        tables = [self._table(n) for n in range(1, size + 1)]
        stop = np.array([self.bank(a * STEP) for a in range(self.top + 1)], float)
        best = np.tile(stop, (size + 1, 1))
        lethal = np.array([self.lethal(a * STEP) for a in range(self.top + 1)])
        # 全部保留后：可以直接结算，也可以重投，这时才算触发连击、得到连击加分
        combo_reroll, combo_steps = (self.after or self).reroll[size], round(rules.combo / STEP)
        risk = [0.] + [bust_rate(n, rules) * rules.bust_cost + rules.one_cost * n / 6
                       - rules.roll_worth * (1 - bust_rate(n, rules)) for n in range(1, size + 1)]
        for a in range(self.top if target else self.top - 1, -1, -1):
            for n, (prob, left, gain, cost, all_kept) in enumerate(tables, 1):
                if not len(prob):
                    continue
                index = np.minimum(a + gain, self.top)
                over = np.maximum(a + gain - self.top, 0) * STEP if self.target is None else 0
                value = best[left, index] + over
                after_combo = combo_reroll[np.minimum(index + combo_steps, self.top)]
                after_all = np.where(lethal[index], value, np.maximum(stop[index] + over, after_combo))
                value = np.where(all_kept, after_all, value)
                value = np.where(left > 0, value - cost, -np.inf)
                self.reroll[n, a] = float(prob @ value.max(axis=1)) - risk[n] - rules.reroll_tax * a * STEP
                if a == self.top and not lethal[a]:
                    # 分数够了但还打不死（要先连击）：会转移到自己这一格、方块更少，所以要立刻更新
                    best[n, a] = max(stop[a], self.reroll[n, a])
            if a < self.top:
                best[:, a] = np.maximum(stop[a], self.reroll[:, a])

    def _table(self, n):
        rows = [(o, p) for o, p in _outcomes(n, self.rules) if o]
        shape = (len(rows), max((len(o) for o, _ in rows), default=1))
        left, gain, cost = np.zeros(shape, int), np.zeros(shape, int), np.zeros(shape)
        for i, (options, _) in enumerate(rows):
            for j, (k, points, loss) in enumerate(options):
                left[i, j] = (n - k) or self.rules.size
                gain[i, j] = max(1, round((points + self.rules.roll_gain * n) / STEP))
                cost[i, j] = loss
        all_kept = left == self.rules.size
        return np.array([p for _, p in rows]), left, gain, cost, all_kept

    def bank(self, points):
        if points < self.rules.end_floor:
            return 0
        if 0 < points < self.rules.end_bonus[0]:
            points += self.rules.end_bonus[1]
        if self.rules.combo_to_kill and self.after:
            # 一个连击回合通常能打一千多，血量压到那以下之后，没连击的伤害就没有意义了
            return min(points, max(0, self.target - COMBO_TURN)) + points / 1000
        points *= self.rules.no_combo_keep
        if self.rules.all_in and self.target and points < self.target:
            return points / 1000            # 只在必然打不死时用来分高低
        if self.target is None or points < self.target:
            return points
        return self.target + self.rules.kill_bonus

    def reroll_value(self, points, n):
        a = round(points) // STEP
        if self.target:
            return float(self.reroll[n][min(a, self.top)])
        return float(self.reroll[n][a]) if a < self.top else 0.0

    def after_keeping(self, kept, total):
        """保留 kept 个、一共 total 个之后该用的策略：全部保留再重投就触发了连击。"""
        return self.after if self.after and kept == total else self

    def lethal(self, points):
        """现在结算就能打死对手。"""
        return bool(self.target) and self.bank(points) >= self.target

    def should_reroll(self, kept, total, points):
        """保留 kept 个（共 total 个）、得到 points 分之后，是否继续掷。能打死就不再冒险。"""
        return not self.lethal(points) and self._next_roll(kept, total, points) > self.bank(points) + 1

    def _next_roll(self, kept, total, points):
        if kept == total:
            return self.after_keeping(kept, total).reroll_value(points + self.rules.combo, self.rules.size)
        return self.reroll_value(points, total - kept)

    def choose(self, dice, points=0):
        """返回 (保留的方块下标, 是否继续掷, 保留后的分数)；爆掉时返回 None。"""
        options = best_keeps(tuple(sorted(dice)), self.rules)
        if not options:
            return None

        def key(option):
            total = points + option[1]
            value = self.bank(total)
            if not self.lethal(total):
                value = max(value, self._next_roll(option[0], len(dice), total))
            return round(value - option[3]), option[1]      # 价值相同时选分数高的，免得白白多掷

        k, pts, kept, _ = max(options, key=key)
        total = points + pts
        need, indexes = Counter(kept), []
        for i, d in enumerate(dice):
            if need[d]:
                need[d] -= 1
                indexes.append(i)
        return indexes, self.should_reroll(k, len(dice), total), total
