"""Square Up: Game of Fate. Scoring and decisions; pure calculation without ok-ww.

Rules: roll six dice and keep at least one scoring hand each time; the rest can be rolled again. A roll without any
scoring hand is a bust and clears the points of the turn. Keeping all six is a Combo: all six can be rolled again.
"""
from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import combinations, combinations_with_replacement
from math import factorial

import numpy as np

FACES = range(1, 7)
STEP = 25
COMBO_TURN = 1200        # Rough score of a turn with a Combo
STRAIGHTS = (
    ((1, 1, 1, 1, 1, 1), 1500),
    ((0, 1, 1, 1, 1, 1), 750),
    ((1, 1, 1, 1, 1, 0), 500),
)


@dataclass(frozen=True)
class Rules:
    """Effects of emblems, curios and opponents on the rules. The defaults are the basic rules."""
    one: int = 100                 # A single 1
    five: int = 50                 # A single 5
    big: float = 1.0               # Factor for hands of four or more dice
    groups: bool = True            # Whether three or more of a kind and three pairs score
    pairs: tuple = ()              # Points for a pair of 1 to 6; empty if pairs do not score
    pairs_bonus: float = 1.        # Factor for keeping two or more pairs at once
    only_pairs: int = 0            # Extra points if only pairs are kept
    straights: tuple = STRAIGHTS
    free: int = 0                  # Elixir Number: can be kept alone, but scores nothing
    free_damage: int = 0           # Damage dealt directly by each Elixir Number kept
    scale: float = 1.              # Factor for all hands
    roll_gain: int = 0             # Average points gained by rolling each die (Blazing State)
    roll_worth: int = 0            # Extra value of each successful roll, such as energy; not part of the score
    combo: int = 0                 # Extra points for each Combo
    min_keep: int = 1              # Fewest dice to keep each time; a bust if impossible
    max_keep: int = 8
    size: int = 6                  # Number of dice when all are rolled again
    keep_cost: tuple = (0,) * 9    # Cost of keeping n dice, as our own HP lost
    group_cost: int = 0            # Our HP lost by keeping three or more of a kind or three pairs
    one_cost: int = 0              # Our HP lost for each 1 rolled
    bust_cost: int = 0             # Our extra HP lost by a bust
    end_floor: int = 0             # Banking fewer points than this gives nothing
    end_bonus: tuple = (0, 0)      # Banking fewer than [0] points adds [1] points
    reroll_tax: float = 0.         # Average share of the points lost by each reroll
    kill_bonus: int = 0            # Defeating the opponent saves us a hit, expressed as points
    no_combo_keep: float = 1.      # Share of the points that can be banked without a Combo this turn
    combo_to_kill: bool = False    # The opponent can only be defeated in a turn with a Combo
    all_in: bool = False           # The match is lost unless the opponent is defeated this turn
    faces: tuple = (1, 2, 3, 4, 5, 6)  # What each face counts as


BASE = Rules()


def _counts(dice):
    c = Counter(dice)
    return tuple(c[f] for f in FACES)


@lru_cache(maxsize=None)
def score_counts(counts, rules=BASE):
    """Best score when all these dice are kept, or None if any of them cannot be part of a hand."""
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
    """A sorted roll -> ((number kept, points, dice kept, cost), ...), with only the best score for each number and cost."""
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
    """All results of rolling n dice, merged by options: ((options, probability), ...), each option being (number kept,
    points, cost)."""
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
    """Maximises the expected useful damage of this turn. target is the opponent's remaining HP; anything above it is wasted."""

    def __init__(self, target=None, cap=30000, rules=BASE):
        self.target, self.rules = target, rules
        size = rules.size
        # For rules that change with a Combo: use the normal rules after it
        needs_combo = target and (rules.combo_to_kill or rules.no_combo_keep < 1)
        self.after = Policy(target, cap, replace(rules, combo_to_kill=False, no_combo_keep=1.)) if needs_combo else None
        # Without a Combo only a share of the points counts, so more of them are needed for the kill
        needed = 0 if target is None else target / (rules.no_combo_keep or 1)
        limit = cap if target is None else min(cap, max(needed, rules.end_floor, rules.end_bonus[0]))
        self.top = int(-(-limit // STEP))
        # reroll[n][a]: expected value of rolling n dice with a*STEP points; the last column means "above the limit"
        self.reroll = np.zeros((size + 1, self.top + 1))
        tables = [self._table(n) for n in range(1, size + 1)]
        stop = np.array([self.bank(a * STEP) for a in range(self.top + 1)], float)
        best = np.tile(stop, (size + 1, 1))
        lethal = np.array([self.lethal(a * STEP) for a in range(self.top + 1)])
        # After keeping all dice, either bank or roll again; only rolling again triggers the Combo and its bonus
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
                after_combo = combo_reroll[np.minimum(index + combo_steps, len(combo_reroll) - 1)]
                after_all = np.where(lethal[index], value, np.maximum(stop[index] + over, after_combo))
                value = np.where(all_kept, after_all, value)
                value = np.where(left > 0, value - cost, -np.inf)
                self.reroll[n, a] = float(prob @ value.max(axis=1)) - risk[n] - rules.reroll_tax * a * STEP
                if a == self.top and not lethal[a]:
                    # Enough points but no kill yet (a Combo is needed): leads back to this column with fewer dice, so update
                    # it right away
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
            # A Combo turn usually scores over a thousand; once the HP is below that, damage without a Combo is pointless
            return min(points, max(0, self.target - COMBO_TURN)) + points / 1000
        points *= self.rules.no_combo_keep
        if self.rules.all_in and self.target and points < self.target:
            return points / 1000            # Only used to rank choices that cannot win
        if self.target is None or points < self.target:
            return points
        return self.target + self.rules.kill_bonus

    def reroll_value(self, points, n):
        a = round(points) // STEP
        if self.target:
            return float(self.reroll[n][min(a, self.top)])
        return float(self.reroll[n][a]) if a < self.top else 0.0

    def after_keeping(self, kept, total):
        """The policy to use after keeping kept of total dice; keeping all and rolling again triggers a Combo."""
        return self.after if self.after and kept == total else self

    def lethal(self, points):
        """Whether banking now defeats the opponent."""
        return bool(self.target) and self.bank(points) >= self.target

    def should_reroll(self, kept, total, points):
        """Whether to roll again after keeping kept of total dice with this many points. Takes no more risks once the kill
        is certain."""
        return not self.lethal(points) and self._next_roll(kept, total, points) > self.bank(points) + 1

    def _next_roll(self, kept, total, points):
        if kept == total:
            return self.after_keeping(kept, total).reroll_value(points + self.rules.combo, self.rules.size)
        return self.reroll_value(points, total - kept)

    def choose(self, dice, points=0):
        """Returns (indexes to keep, whether to roll again, points afterwards), or None on a bust."""
        options = best_keeps(tuple(sorted(dice)), self.rules)
        if not options:
            return None

        def key(option):
            total = points + option[1]
            value = self.bank(total)
            if not self.lethal(total):
                value = max(value, self._next_roll(option[0], len(dice), total))
            return round(value - option[3]), option[1]      # Prefer more points for the same value, to avoid needless rolls

        k, pts, kept, _ = max(options, key=key)
        total = points + pts
        need, indexes = Counter(kept), []
        for i, d in enumerate(dice):
            if need[d]:
                need[d] -= 1
                indexes.append(i)
        return indexes, self.should_reroll(k, len(dice), total), total
