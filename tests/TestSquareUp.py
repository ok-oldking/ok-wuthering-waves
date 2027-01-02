"""Square Up: Game of Fate. Scoring, strategy, special effects, recognition, loadouts and the course of a match."""
import ast
import gettext
import json
import random
import re
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import cv2
import numpy as np

from ok import TaskDisabledException, TriggerTask
import src.task.SquareUpTask as task_module
import src.task.square_up.chain as chain_module
import src.task.square_up.setup as setup_module
from src.task.square_up.chain import CHAIN, MAX_LOSSES, ROW, ChainMixin
from src.task.square_up.effects import parse_effect
from src.task.square_up.emblems import emblem_rules
from src.task.square_up.loadout import english_name, full_name, recommend
from src.task.square_up.setup import SetupError, SetupMixin
from src.task.square_up.strategy import Policy, Rules, best_keeps, bust_rate, score
from src.task.square_up.texts import ENGLISH, both
from src.task.square_up.vision import HEIGHT, LABEL_Y, STRIP, WIDTH, read_dice, read_elixir


class TestStrategy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.policy = Policy()

    def test_scores(self):
        for dice, points in (((1,), 100), ((5,), 50), ((2,), None), ((2, 2), None), ((1, 1, 1), 1000),
                             ((3, 3, 3), 300), ((3,) * 4, 600), ((3,) * 5, 1200), ((3,) * 6, 2400),
                             ((1, 2, 3, 4, 5), 500), ((2, 3, 4, 5, 6), 750), ((1, 2, 3, 4, 5, 6), 1500),
                             ((2, 2, 3, 3, 4, 4), 1000), ((1, 1, 1, 5), 1050), ((1, 2), None),
                             ((1, 1, 2, 3, 4, 5), 600)):
            self.assertEqual(score(dice), points, dice)

    def test_bust_rates(self):
        for n, pct in ((6, 2.3), (5, 7.7), (4, 15.7), (3, 27.8), (2, 44.4), (1, 66.7)):
            self.assertAlmostEqual(bust_rate(n) * 100, pct, delta=.06)

    def test_choice_is_legal(self):
        rng = random.Random(1)
        for _ in range(3000):
            dice = [rng.randint(1, 6) for _ in range(rng.randint(1, 6))]
            points = rng.randrange(0, 4000, 50)
            choice = self.policy.choose(dice, points)
            if choice is None:
                self.assertEqual(best_keeps(tuple(sorted(dice))), ())
            else:
                kept, _, total = choice
                self.assertEqual(score([dice[i] for i in kept]), total - points)

    def test_ends_when_lethal(self):
        self.assertFalse(Policy(target=100).choose([1, 2, 3, 3, 4, 6])[1])

    def test_simulated_average_matches_expectation(self):
        rng, total, turns = random.Random(7), 0, 40000
        for _ in range(turns):
            points, n = 0, 6
            while True:
                choice = self.policy.choose([rng.randint(1, 6) for _ in range(n)], points)
                if choice is None:
                    points = 0
                    break
                kept, again, points = choice
                n = (n - len(kept)) or 6
                if not again:
                    break
            total += points
        self.assertAlmostEqual(total / turns, self.policy.reroll_value(0, 6), delta=20)

    def test_matches_published_thresholds(self):
        """Same average score and banking thresholds as published by the tooltip.gg helper."""
        self.assertAlmostEqual(self.policy.reroll_value(0, 6), 617, delta=1)
        bedrock = Policy(rules=Rules(one=150, five=75))
        for policy, expected in ((self.policy, {5: 3450, 4: 1050, 3: 450, 2: 300, 1: 350}),
                                 (bedrock, {5: 4150, 4: 1350, 3: 575, 2: 325, 1: 375})):
            for n, threshold in expected.items():
                points = next(p for p in range(50, 9000, 25) if policy.reroll_value(p, n) <= p)
                self.assertLessEqual(abs(points - threshold), 25, (n, points, threshold))

    def test_seven_dice(self):
        policy = Policy(2000, rules=Rules(size=7))
        self.assertEqual(score((2, 2, 3, 3, 4, 4, 1)), 1100)
        self.assertEqual(score((1, 1, 1, 1, 5, 5, 5)), 2500)
        kept, again, total = policy.choose([1, 1, 5, 5, 5, 3, 4])
        self.assertTrue(kept and total)
        self.assertGreater(policy.reroll_value(0, 7), policy.reroll_value(0, 6))

    def test_bust_penalty_is_more_careful(self):
        careful = Policy(3000, rules=Rules(bust_cost=500))
        normal = Policy(3000)
        for n in range(1, 6):
            stop = [next(p for p in range(50, 3000, 25) if q.reroll_value(p, n) <= p) for q in (careful, normal)]
            self.assertLessEqual(*stop)
        self.assertFalse(careful.choose([5, 5, 5, 1, 2], 0)[1])

    def test_all_in_on_last_turn(self):
        # Almost enough for the kill, on the last turn: normally it would bank, now it must go on
        self.assertFalse(Policy(480).choose([1, 1, 1, 2, 3][2:], 350)[1])
        kept, again, total = Policy(480, rules=Rules(all_in=True)).choose([1, 2, 3], 350)
        self.assertTrue(again)
        self.assertFalse(Policy(480, rules=Rules(all_in=True)).choose([5, 5, 5, 2], 0)[1])

    def test_never_kills_itself(self):
        deadly = Policy(965, rules=Rules(group_cost=10 ** 6))
        kept, _, _ = deadly.choose([1, 1, 5, 5, 5, 5])
        self.assertLess(sum(1 for i in kept if i >= 2), 3)      # Cannot be read as three 5s
        self.assertEqual(len(Policy(965, rules=Rules(group_cost=100)).choose([1, 1, 5, 5, 5, 5])[0]), 6)
        pairs = Rules(**emblem_rules('聚响徽记', 1), group_cost=10 ** 6)       # Pairs hurt as well
        self.assertEqual(Policy(965, rules=pairs).choose([1, 2, 3, 4, 6, 6])[0], [0])

    def test_pushes_for_a_close_kill(self):
        # 645 HP left, 630 points and three dice: worth another roll when so close
        self.assertFalse(Policy(645).choose([5, 5, 5, 3, 6, 6], 130)[1])
        self.assertTrue(Policy(645, rules=Rules(kill_bonus=500)).choose([5, 5, 5, 3, 6, 6], 130)[1])

    def test_reroll_tax_stops_earlier(self):
        taxed, normal = Policy(4000, rules=Rules(reroll_tax=.15)), Policy(4000)
        for n in (4, 5, 6):
            stop = [next((p for p in range(50, 4000, 25) if q.reroll_value(p, n) <= p), 4000) for q in (taxed, normal)]
            self.assertLess(*stop)

    def test_never_rerolls_a_certain_kill(self):
        for extra in ({'roll_worth': 80}, {'free': 6, 'free_damage': 100}, {'scale': 1.2, 'roll_gain': 84},
                      emblem_rules('聚响徽记', 3)):
            policy = Policy(300, rules=Rules(**extra, kill_bonus=500))
            for kept in range(1, 7):
                self.assertFalse(policy.should_reroll(kept, 6, 300), (extra, kept))

    def test_combo_points_only_come_with_the_reroll(self):
        # Keeping all gives 550, and only the 450 for a Combo reaches 900: banking does not win, so roll again
        policy = Policy(900, rules=Rules(combo=450, kill_bonus=500))
        self.assertEqual(policy.choose([1, 1, 3, 3, 3, 5])[1:], (True, 550))

    def test_counts_the_kill_after_the_cut_without_a_combo(self):
        # 950 points deal only 570 without a Combo; one more roll almost always reaches the 1000 needed for 600 HP
        policy = Policy(600, rules=Rules(no_combo_keep=.6, kill_bonus=500))
        self.assertFalse(policy.lethal(950))
        self.assertTrue(policy.lethal(1000))
        self.assertTrue(policy.should_reroll(1, 6, 950))
        self.assertFalse(policy.should_reroll(1, 6, 1000))

    def test_needs_combo_to_kill(self):
        rules = Rules(one=150, five=75, big=1.2, combo=450, kill_bonus=500)
        special, normal = Policy(187, rules=replace(rules, combo_to_kill=True)), Policy(187, rules=rules)
        self.assertFalse(normal.choose([1, 1, 1, 5, 5, 5])[1])
        self.assertTrue(special.choose([1, 1, 1, 5, 5, 5])[1])      # Keeping all dice is only a Combo after rolling again
        self.assertTrue(special.choose([1, 1, 1, 2, 2, 6])[1])      # Plenty of points but no Combo yet, so banking is pointless
        self.assertFalse(special.after.choose([1, 2, 3, 3, 4, 6], 1500)[1])     # Bank once there was a Combo

        def win_rate(first):
            rng, wins = random.Random(3), 0
            for _ in range(4000):
                policy, points, n = first, 0, 6
                combo = False
                while True:
                    choice = (policy.after if combo and policy.after else policy).choose(
                        [rng.randint(1, 6) for _ in range(n)], points)
                    if choice is None:
                        break
                    kept, again, points = choice
                    combo = combo or len(kept) == n and again
                    n = (n - len(kept)) or 6
                    if not again:
                        wins += combo and points >= 187
                        break
            return wins / 4000
        self.assertLess(win_rate(normal), .02)
        self.assertGreater(win_rate(special), .25)

    def test_prefers_combo_when_points_are_cut(self):
        policy = Policy(5000, rules=Rules(no_combo_keep=.6))
        self.assertAlmostEqual(policy.bank(1000), 600)
        self.assertEqual(policy.after.bank(1000), 1000)
        self.assertFalse(Policy(5000).choose([1, 1, 2, 3, 4], 500)[1])
        self.assertTrue(policy.choose([1, 1, 1, 5, 5, 5])[1])

    def test_elixir_number_saves_bad_rolls(self):
        rules = Rules(free=6, free_damage=100)
        policy = Policy(1800, rules=rules)
        self.assertIsNone(Policy(1800).choose([2, 3, 3, 4, 4, 6]))
        self.assertEqual(policy.choose([2, 3, 3, 4, 4, 6]), ([5], True, 0))
        self.assertLess(bust_rate(3, rules), bust_rate(3))
        self.assertGreater(policy.reroll_value(0, 6), Policy(1800).reroll_value(0, 6))

    def test_special_rules(self):
        self.assertIsNone(Policy(2000, rules=Rules(min_keep=2)).choose([1, 2, 3, 4, 6, 6]))
        kept, _, _ = Policy(2000, rules=Rules(max_keep=4)).choose([1, 1, 1, 5, 5, 5])
        self.assertLessEqual(len(kept), 4)
        self.assertTrue(Policy(2000, rules=Rules(end_floor=500)).choose([1, 2, 3], 300)[1])
        self.assertEqual(score([4, 4, 4, 4], Rules(big=1.2)), 960)


class TestEffects(unittest.TestCase):
    def test_texts_seen_in_game(self):
        for text, rules in (
                ('在挑战开始时，双方均额外获得一枚「苍白方块」。', {}),
                ('每次「空掷」时，自身额外受到500点「伤害」。该效果对双方均生效。', {'bust_cost': 500}),
                ('每回合第一次投掷方块时，1个非「1或5点」的方块会变为「5点」。该效果对双方均生效。', {}),
                ('选取方块时若选取了偶数个方块，将受到444点「伤害」。该效果对双方均生效。',
                 {'keep_cost': (0, 0, 444, 0, 444, 0, 444, 0, 444)}),
                ('若我方单回合内获得的「分数」小于500，则「结算」时，清空获得的所有分数。', {'end_floor': 500}),
                ('每次选取方块的数量必须大于1，若投掷后仅1枚可以选取，则「空掷」。该效果对双方均生效。', {'min_keep': 2}),
                ('选取方块时若正好选取1枚方块，将受到300点「伤害」。该效果对双方均生效。',
                 {'keep_cost': (0, 300, 0, 0, 0, 0, 0, 0, 0)}),
                ('对局开始4个回合后，我方失败。', {'turn_limit': 4}),
                ('我方「生命值」低于20%时，本局挑战失败。', {'lose_below': .2}),
                ('若对手在对局开始后的3个回合内被击败，则会重新复活，并恢复当前阶段50%的「生命值」。', {}),
                ('手单次受到的「伤害」大于阶段内总「生命值」的25%时，只会受到相当于总「生命值」25%的伤害', {'hit_cap': .25}),
                ('生命阶段一：选取「同点」、「三对」和「对子」时，自身受到100点「伤害」。生命阶段二：包含偶数点的分数组合「基础分数」提高10%。',
                 {'group_cost': 100}),
                ('每回合首次选取「对子」、「三对」或「同点」时额外获得200点「分数」。该效果对双方均生效。', {}),
                ('每次「重投」时，有30%的概率使当前积累的「回合分数」减半。该效果对双方均生效。', {'reroll_tax': .15}),
                ('每回合首次选取「顺子」时，额外获得200点「分数」。该效果对双方均生效。', {}),
                ('每次完成选取时，自身受到200点「伤害」。该效果对双方均生效。', {'keep_cost': (0,) + (200,) * 8}),
                ('投掷方块时每投出1个「1点」，将受到150点「伤害」。该效果对双方均生效。', {'one_cost': 150}),
                ('余非本回合中我方触发过「连击」，否则对手无法被击败，伤害无法使其「生命值」降低至1点以下。', {'combo_to_kill': True}),
                ('方于本回合内未能触发「连击」，则「结算」时已获得的「分数」降低40%；若触发「连击」，则发时，额外获得相当于当前「分数」20%的分数。',
                 {'no_combo_keep': .6}),
                ('投掷方块时，所有掷出的「5点」均会变为「6点」。该效果对双方均生效。', {'faces': (1, 2, 3, 4, 6, 6)})):
            self.assertEqual(parse_effect(text), rules, text)

    def test_english_texts(self):
        """Texts of the English client. Spaces are often lost in recognition, so they must work without them too."""
        for text, rules in (
                ('Each time a player goes Busted, they take 500 extra damage. Applies to both sides.', {'bust_cost': 500}),
                ('Keeping an even number of Squares deals 444 damage to the person themselves.',
                 {'keep_cost': (0, 0, 444, 0, 444, 0, 444, 0, 444)}),
                ('Take 444 damage when keeping an even number of Squares. Applies to both sides.',        # Wording seen in game
                 {'keep_cost': (0, 0, 444, 0, 444, 0, 444, 0, 444)}),
                ('Take 300 damage when keeping exactly 1 Square.', {'keep_cost': (0, 300, 0, 0, 0, 0, 0, 0, 0)}),
                ('Take 150 damage for each rolled Square showing 1.', {'one_cost': 150}),
                ('Take 150 damage for every 1 Square rolled showing 1 Applies to both sides.', {'one_cost': 150}),
                ('Keep more than 1 Square simultaneously. If only 1 can be kept after a roll, the turn is Busted. '
                 'Applies to both sides.', {'min_keep': 2}),
                ('Keep up to 4 Squares at once.', {'max_keep': 4}),
                ('After 4 turns, you lose the match.', {'turn_limit': 4}),
                ('Take 100 damage when keeping a Pair, Three Pairs, or Trips.', {'group_cost': 100}),
                ('If you score fewer than 500 points in one turn, choosing End will clear all points earned that turn.',
                 {'end_floor': 500}),
                ('Every 5 rolled becomes a 6. This effect applies to both sides.', {'faces': (1, 2, 3, 4, 6, 6)}),
                ('You lose the match after 4 turns.', {'turn_limit': 4}),
                ('Keeping exactly 1 Square at once deals 300 damage to the person themselves.',
                 {'keep_cost': (0, 300, 0, 0, 0, 0, 0, 0, 0)}),
                ('One must keep more than 1 Square simultaneously. If only 1 can be kept after a roll, they go Busted.',
                 {'min_keep': 2}),
                ("If a single hit deals more than 25% of your opponent's Max HP for the current phase, they only take damage "
                 'equal to 25% of that Max HP.', {'hit_cap': .25}),
                ('When a player Ends with a score below 300, they gain 300 extra points.', {'end_bonus': (300, 300)}),
                ('One can keep no more than 4 Squares at once. This effect applies to both sides.', {'max_keep': 4}),
                ("For each Rerolls, there is a 30% chance the person's accumulated turn score is halved.", {'reroll_tax': .15}),
                ('After each keep, the player takes 200 damage. Applies to both sides.', {'keep_cost': (0,) + (200,) * 8}),
                ('Every 1 rolled Square showing 1 deals 150 damage to the person themselves.', {'one_cost': 150}),
                ('HP Phase 1: The player takes 100 damage when keeping a Four, Five, or Six of a Kind, Three Pairs, or a Pair.',
                 {'group_cost': 100}),
                ('Increase the base points of Single Squares by 100% and reduce that of all other Scoring Hands by 50%. '
                 'Applies to both sides.', {'single_boost': (2, .5)}),
                ('If your HP falls below 20%, you lose the match.', {'lose_below': .2}),
                ('Cannot keep more than 4 Squares at once.', {'max_keep': 4}),
                ('Players may not keep more than 4 Squares at once.', {'max_keep': 4}),
                ('Cannot keep more than 1 Square at once.', {'max_keep': 1}),
                ('Take 200 damage when keeping Squares.', {'keep_cost': (0,) + (200,) * 8}),
                ('Take 444 damage when keeping an even number of Squares 一 Applies to both sides.',        # Misread dash
                 {'keep_cost': (0, 0, 444, 0, 444, 0, 444, 0, 444)}),
                ('Take 500 extra damage when going Busted.', {'bust_cost': 500}),
                ('Take 200 damage after each keep.', {'keep_cost': (0,) + (200,) * 8}),
                ('Take 200 damage each time you keep Squares.', {'keep_cost': (0,) + (200,) * 8}),
                ('On odd-numbered turns, going Busted causes you to take 500 damage.', {'bust_cost': 500}),
                ('Before you trigger a Combo in this turn, your opponent cannot be defeated and their HP cannot be reduced '
                 'to below 1 by damage.', {'combo_to_kill': True}),
                ('If you do not trigger a Combo this turn, reduce your accumulated score by 40% when you End.',
                 {'no_combo_keep': .6}),
                ('On the first roll of each turn, 1 Square showing numbers other than 1 or 5 change to 5.', {}),
                ('Whenever either side takes damage, the other side also takes 200 damage.', {}),
                ('The first time of each turn a player keeps a Straight, they gain 200 extra points.', {}),
                ("If your opponent is defeated within the first 3 turns, they will revive with 50% of their HP.", {})):
            for seen in (text, text.replace(' ', '')):
                self.assertEqual(parse_effect(seen), rules, seen)

    def test_expected_wordings(self):
        """Not seen in game yet; guessed from guides."""
        for text, rules in (
                ('选取方块时，最多选取4个方块。', {'max_keep': 4}),
                ('每次选取的方块需多于1个，否则视为空掷。', {'min_keep': 2}),
                ('结算时，若分数低于300，则额外获得300点分数。', {'end_bonus': (300, 300)})):
            self.assertEqual(parse_effect(text), rules, text)

    def test_traditional_chinese_texts(self):
        """Raw Traditional Chinese and ok-script's jp2t+t2s auto-simplified forms (e.g. 連擊→联击, 機率→机率)."""
        from opencc import OpenCC
        jp2t, t2s = OpenCC('jp2t'), OpenCC('t2s')
        for text, rules in (
                ('每次「重投」時，有50%的機率使當前積累的「回合分數」減半。', {'reroll_tax': .25}),
                ('除非本回合中我方觸發過「連擊」，否則對手無法被擊敗，傷害無法使其「生命值」降低至1點以下。', {'combo_to_kill': True}),
                ('若我方於本回合內未能觸發「連擊」，則「結算」時已獲得的「分數」降低50%。', {'no_combo_keep': .5}),
                ('每次「空擲」時，自身受到300點「傷害」。', {'bust_cost': 300})):
            for seen in (text, t2s.convert(jp2t.convert(text))):
                self.assertEqual(parse_effect(seen), rules, seen)

    def test_floor_applies_even_when_enemy_is_almost_dead(self):
        policy = Policy(30, rules=Rules(end_floor=500))
        kept, again, total = policy.choose([1, 2, 3, 4, 4, 6])
        self.assertTrue(again)                       # 100 points would be cleared, so it must go on
        self.assertFalse(policy.choose([5, 5, 5, 2, 3])[1])   # 500 points are enough


class TestEmblems(unittest.TestCase):
    def test_resound_scores_pairs_instead_of_groups(self):
        rules = Rules(**emblem_rules('聚响徽记', 1))
        for dice, points in (((1, 1), 350), ((6, 6), 250), ((2, 2, 2), None), ((1, 1, 1), 450), ((5, 5, 5), 250),
                             ((4, 4, 4, 4), 300), ((1, 2, 3, 4, 5), 500), ((3, 3, 5), 170), ((2, 3), None)):
            self.assertEqual(score(dice, rules), points, dice)

    def test_resound_level_bonuses(self):
        rules = Rules(**emblem_rules('聚响徽记', 3))
        self.assertEqual(score((1, 1), rules), 400)                         # Only pairs, +50
        self.assertEqual(score((1, 1, 6, 6), rules), 710)                   # (350+250)*1.1+50
        kept, _, _ = Policy(1800, rules=rules).choose([1, 1, 2, 3, 4, 6])
        self.assertEqual(kept, [0, 1])

    def test_ensemble_scores_short_runs(self):
        rules = Rules(**emblem_rules('共舞徽记', 1))
        for dice, points in (((2, 3, 4), 600), ((4, 5, 6), 600), ((3, 4, 5, 6), 750), ((1, 2, 3, 4, 5), 900),
                             ((1, 2, 3, 4, 5, 6), 1250), ((1, 1, 1), 300), ((2, 2, 2), None), ((3, 3), None),
                             ((2, 3, 4, 2, 3, 4), 1200), ((2, 4, 6), None)):
            self.assertEqual(score(dice, rules), points, dice)
        self.assertEqual(score((2, 3, 4), Rules(**emblem_rules('共舞徽记', 3))), 720)

    def test_banks_when_rerolling_cannot_help(self):
        # Six dice never bust with Resound, but it should bank as soon as the points are enough
        policy = Policy(115, rules=Rules(**emblem_rules('聚响徽记', 3), kill_bonus=500))
        self.assertFalse(policy.choose([5, 5, 5, 5, 6, 6], 50)[1])


IMAGES = Path(__file__).with_name('images') / 'square_up'


def load(path):
    """Test images only hold the strip with the labels; put it back in place in a full frame."""
    strip = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
    frame = np.zeros((HEIGHT, WIDTH, 3), np.uint8)
    frame[LABEL_Y - STRIP:LABEL_Y + STRIP] = strip
    return frame


class TestVision(unittest.TestCase):
    def test_opponent_hp_crop_excludes_heart_and_keeps_digits(self):
        # On the 1920x1080 tutorial board the heart ends at x=1367.
        # Including it in OCR turned the opponent's 666 HP into 2666.
        left, top, right, bottom = task_module.ENEMY_HP
        self.assertGreater(int(left * 1920), 1367)
        self.assertLessEqual(round(left * 1920), 1377)
        self.assertLessEqual(round(top * 1080), 283)
        self.assertGreaterEqual(round(right * 1920), 1431)
        self.assertGreaterEqual(round(bottom * 1080), 311)

    def test_real_screens(self):
        # File name: number_values_selection.jpg
        files = sorted(IMAGES.glob('*.jpg'))
        self.assertTrue(files)
        for path in files:
            _, values, selected = path.stem.split('_')
            values = '' if values == 'none' else values
            selected = '' if selected == 'none' else selected
            for size in ((2560, 1440), (1920, 1080), (1600, 900)):
                dice = read_dice(cv2.resize(load(path), size, interpolation=cv2.INTER_AREA))
                self.assertEqual(''.join(str(d.value) for d in dice), values, (path.name, size))
                self.assertEqual(''.join(str(int(d.selected)) for d in dice), selected, (path.name, size))

    def test_elixir_number(self):
        # File name: number_elixir.png
        files = sorted((IMAGES / 'elixir').glob('*.png'))
        self.assertTrue(files)
        for path in files:
            frame = np.zeros((HEIGHT, WIDTH, 3), np.uint8)
            frame[1150:1224, 225:299] = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_COLOR)
            for size in ((2560, 1440), (1920, 1080), (1600, 900)):
                self.assertEqual(read_elixir(cv2.resize(frame, size, interpolation=cv2.INTER_AREA)),
                                 int(path.stem.split('_')[1]), (path.name, size))


DICE = ['苍白方块'] * 6 + ['乌木方块', '靛青方块', '翠蓝方块', '瑰盐方块...', '铸铁方块.', '暗绿方块']

EVEN = '选取方块时若选取了偶数个方块，将受到444点「伤害」。'


class TestLoadout(unittest.TestCase):
    def test_new_player_gets_what_they_have(self):
        build = recommend(['苍白方块'] * 6 + ['翠蓝方块'], ['机兵模型'])
        self.assertEqual(build['dice'], ['翠蓝方块'] + ['苍白方块'] * 5)
        self.assertEqual(build['curios'], ['机兵模型'])

    def test_full_collection(self):
        build = recommend(DICE, ['机兵模型', '仿制长剑'], '每回合第一次投掷方块时，1个非「1或5点」的方块会变为「5点」。')
        self.assertNotIn('苍白方块', build['dice'])
        self.assertIn('瑰盐方块·二', build['dice'])
        self.assertEqual(build['curios'], ['仿制长剑'])

    def test_emblem_changes_preferences(self):
        bag = DICE + ['黑曜方块', '黑曜方块', '暗金方块', '紫晶方块·二', '紫晶方块·二']
        self.assertIn('暗金方块', recommend(bag, emblem='聚响徽记')['dice'])
        dance = recommend(bag, ['旧闹钟', '单车模型'], emblem='共舞徽记')
        self.assertEqual((dance['dice'].count('紫晶方块·二'), dance['curios']), (2, ['单车模型']))
        self.assertFalse({'暗金方块', '黑曜方块'} & set(dance['dice']))

    def test_curios_are_unique(self):
        seen_twice = ['旧闹钟', '旧闹钟', '微缩世界', '棱镜碎片', '棱镜碎片']
        self.assertEqual(recommend([], seen_twice, slots=3)['curios'], ['旧闹钟', '微缩世界', '棱镜碎片'])

    def test_ignores_misread_cells(self):
        self.assertNotIn('000', recommend(['000', '翠蓝方块'] + ['苍白方块'] * 6)['dice'])

    def test_same_choice_whatever_the_order(self):
        bag = DICE + ['新方块甲', '新方块乙', '新方块丙']
        self.assertEqual(recommend(bag), recommend(sorted(bag, reverse=True)))

    def test_english_names(self):
        for text, name in (('Turquoise...', '翠蓝方块'), ('Rose Salt', '瑰盐方块·二'), ('Goldvein.', '暗金方块'), ("Fool's Sail", '愚人之船'),
                           ('Model Me.', '机兵模型'), ('Model Bike', '单车模型'), ('Old Alarm..', '旧闹钟'), ('Pale Squa...', '苍白方块'),
                           ('Portable S.', 'Portable Stereo'), ('Magma Sq..', '熔浆方块'), ('Multi-Tool.', 'Multi-Tool Knife')):
            self.assertEqual(full_name(text), name)
        build = recommend(['Ebony Sq..', 'Turquoise...', 'Gold Squa...'] + ['Pale Squa...'] * 6, ['Replica S...'])
        self.assertEqual((build['dice'][:2], build['curios']), (['翠蓝方块', '乌木方块'], ['仿制长剑']))
        self.assertIn('纯金方块', build['dice'])
        for text, name in (('Amethvst', '紫晶方块·二'), ('Rubble Tr', '气泡陷阱'), ('imestone', '灰岩方块·二'), ('FhonvSa', 'FhonvSa')):
            self.assertEqual(full_name(text), name)         # Real misreads
        self.assertEqual([english_name(n) for n in ('翡翠方块·一', '旧闹钟', 'Brass Key')], ['Emerald Square I', 'Old Alarm Clock', 'Brass Key'])

    def test_equips_one_legendary_die(self):
        for others in (['Gold Squa.'], ['Magma Sq..'], ['纯金方块', '熔浆方块', '桂冠方块']):
            dice = recommend(['Goldvein'] + others + ['Pale Squa.'] * 6)['dice']
            self.assertEqual((len(dice), len(set(dice))), (6, 2), others)

    def test_pairs_and_legendary_limits(self):
        build = recommend(DICE + ['黑曜方块', '黑曜方块', '桂冠方块', '暗金方块'])['dice']
        self.assertEqual((build.count('黑曜方块'), '暗金方块' in build, '桂冠方块' in build), (2, True, False))
        self.assertNotIn('黑曜方块', recommend(DICE + ['黑曜方块'])['dice'])
        self.assertEqual(len(recommend(['黑曜方块'] + ['苍白方块'] * 5)['dice']), 6)

    def test_adapts_to_effect(self):
        self.assertEqual(recommend(DICE, ['仿制长剑', '机兵模型'], '所有掷出的「5点」均会变为「6点」。')['curios'], ['机兵模型'])
        self.assertEqual(recommend(DICE, effect=EVEN)['dice'][0], '靛青方块')
        self.assertNotIn('乌木方块', recommend(DICE + ['深空方块'], effect=EVEN)['dice'])

    def test_adapts_to_english_effect(self):
        for effect, wanted, avoided in (
                ('Keeping an even number of Squares deals 444 damage to the person themselves.', '靛青方块', '乌木方块'),
                ('Every 5 rolled becomes a 6.', '机兵模型', '仿制长剑'),
                ('On the first roll of each turn, 1 Square showing numbers other than 1 or 5 change to 5.', '仿制长剑', '机兵模型'),
                ('You lose the match after 4 turns.', '气泡陷阱', '机兵模型')):
            build = recommend(DICE, ['机兵模型', '仿制长剑', '气泡陷阱'], effect)
            chosen = build['dice'][:1] + build['curios']
            self.assertIn(wanted, chosen)
            self.assertNotIn(avoided, chosen)

    def test_only_reacts_to_rules_that_matter(self):
        every_time = '每次完成选取时，自身受到200点「伤害」。'      # Unrelated to odd or even, so the loadout must not change
        self.assertEqual(recommend(DICE, effect=every_time), recommend(DICE))

    def test_traditional_chinese_items_and_effects(self):
        self.assertEqual(full_name('暗金方塊'), '暗金方块')
        self.assertEqual(full_name('瑰鹽方塊…'), '瑰盐方块·二')
        self.assertEqual(full_name('舊鬧鐘'), '旧闹钟')
        build = recommend(['蒼白方塊'] * 6 + ['翠藍方塊', '暗金方塊'], ['機兵模型', '仿製長劍'],
                          effect='每回合第一次投擲方塊時，1個非「1或5點」的方塊會變為「5點」。')
        self.assertEqual(build['dice'][:2], ['暗金方块', '翠蓝方块'])
        self.assertEqual(build['curios'], ['仿制长剑'])


# Right edge of the text on the tabs: most opponents have three, some have only two
THREE = {'简单': .3617, '困难': .5258, '对决': .6766}
TWO = {'简单': .4437, '对决': .595}
RED, WHITE = (75, 53, 195), (224, 237, 244)
OURS = ['暗金方块', '翠蓝方块', '暗绿方块', '铸铁方块·二', '瑰盐方块·二', '乌木方块']


class SetupTask(SetupMixin, ChainMixin):
    width, height = 2560, 1440

    def __init__(self, texts=(), tab='困难', locked=(), equipped=(), layout=THREE, beaten=(), **config):
        self.beaten, self.wager, self.stuck, self.opponent = beaten, 5, False, 'Mimi'
        self.caps = None                    # Old Bottle Caps of the opponent
        self.panel = 0                      # Number of reads until the wager appears
        self.texts, self.locked, self.equipped, self.layout = set(texts), locked, equipped, layout
        self.config, self.actions, self.warnings = config, [], []
        self._details_seen = self._details_since = 0
        self._prepared = self._facing_boss = False
        self._reset_chain()
        self.executor = mock.MagicMock()
        self.show(tab)

    def show(self, tab):
        self.frame = np.zeros((1440, 2560, 3), np.uint8)
        for name, right in self.layout.items():
            x = right - .077
            self.frame[960:1015, round((x - .012) * 2560):round((x + .15) * 2560)] = RED if name == tab else WHITE
            if name in self.beaten:         # The check looks yellowish on a red selected tab
                self.frame[975:1000, round((right + .03) * 2560):round((right + .05) * 2560)] = \
                    (82, 145, 155) if name == tab else (152, 214, 184)

    def _has(self, region, pattern):
        if '槽位' in pattern and not any('槽位' in t for t in self.texts):
            return None                     # The confirmation is not shown
        if region[:2] == (.43, .74):        # The wager
            return SimpleNamespace(name=f'旧瓶盖：{self.wager}') if self.wager is not None and self.panel <= 0 else None
        if pattern == '.':
            return next((t for t in self.texts if '已解锁' in t or '丰饶' in t), None) if region[0] in (.17, .66) else None
        return next((SimpleNamespace(text=t) for t in sorted(self.texts) if re.search(both(pattern), t)), None)

    def click(self, *args, **_):
        target = getattr(args[0], 'text', args)
        self.actions.append(target)
        for name, right in self.layout.items():
            if len(args) == 2 and args[1] == .686 and abs(args[0] - right + .02) < .002 and name not in self.locked:
                self.show(name)
        if target in ('开始挑战', 'Start Challenge'):
            self.texts -= {'挑战详情', 'Details'}
        if target in ((.742, .801), (.355, .801)) and not self.stuck:
            self.wager = 30 if target[0] > .7 else 5
        if target == (.731, .04):
            self.texts |= {'特殊效果', '点击任意空白处继续'}
        if target == (.5, .95):
            self.texts -= {'特殊效果', '点击任意空白处继续'}

    def _cells(self): return [(n, .1, .27, True) for n in self.equipped]
    def _opponent_name(self): return self.opponent
    def _number(self, region):
        if region[0] == .89:
            return self.caps
        if region[0] == .08:
            return None
        self.panel -= 1
        return None if self.wager is None or self.panel >= 0 else 30 if region[0] > .5 else 5
    def ocr(self, *region, **_):
        if region[:2] == (.1, .69):         # The special effect, worded differently for each difficulty
            return [SimpleNamespace(name=self.selected()[0] + '的效果', x=1, y=1000)]
        if region[:2] != (.28, .66):
            return []
        return [SimpleNamespace(name='6' + n if n == '简单' else n, x=(right - .05) * 2560, width=.05 * 2560)
                for n, right in self.layout.items()]

    def selected(self): return [n for n, (_, on, _) in self._tabs().items() if on]
    def next_frame(self): return self.frame
    def wait_until(self, condition, time_out=0): return condition()
    def sleep(self, _): pass
    def scroll(self, *_): pass
    def send_key(self, key, **_): self.actions.append(key)
    def screenshot(self, *_): pass
    def log_info(self, *_, **__): pass
    def log_warning(self, text, **_): self.warnings.append(text)
    def tr(self, text): return text


class TestSetup(unittest.TestCase):
    def test_selects_difficulty_before_starting(self):
        for layout, start in ((THREE, '困难'), (TWO, '对决')):
            for wanted in layout:
                task = SetupTask(['开始挑战'], tab=start, layout=layout)
                task._start_match(wanted)
                self.assertEqual((task.selected(), task.actions[-1]), ([wanted], '开始挑战'))

    def test_never_starts_with_wrong_difficulty(self):
        for task, wanted in ((SetupTask(['开始挑战'], tab='对决', locked=THREE), '简单'),
                             (SetupTask(['开始挑战'], tab='简单', layout=TWO), '困难')):
            with self.assertRaises(SetupError):
                task._start_match(wanted)
            self.assertNotIn('开始挑战', task.actions)

    def test_confirms_empty_slot_dialog(self):
        task = SetupTask(['简单', '开始挑战', '存在空收藏品槽位，确认开始挑战？', '确定'], tab='简单')
        task._start_match('简单')
        self.assertEqual(task.actions[-1], '确定')

    def test_ranked_opponent_has_no_tabs(self):
        task = SetupTask(['开始挑战'], tab=None, layout={})
        task._start_match('对决')
        self.assertEqual((task.actions, task._auto_started), (['开始挑战'], 'ranked'))      # Ranked matches cost no caps

    def test_failed_ocr_is_not_mistaken_for_ranked(self):
        # The tabs are there but their text is never read: Duel may be selected, so it must not start
        task = SetupTask(['开始挑战'], tab='对决')
        task.ocr = lambda *_, **__: []
        with self.assertRaises(SetupError):
            task._start_match('简单')
        self.assertEqual(task.actions, [])

    def test_creates_new_build_instead_of_touching_players(self):
        texts = ['编辑', '完成调整', '空白方案', '新建方案', '请选择残象徽记']
        for config, equipped in (({}, ['苍白方块'] * 6), ({'_auto_build': OURS}, ['苍白方块'] * 6)):
            task = SetupTask(texts, equipped=equipped, **config)
            task._current_slot = lambda: '01'
            self.assertEqual(task._open_own_build(), '01')
            self.assertEqual(task.actions[-2:], ['空白方案', '新建方案'])
            self.assertNotIn(setup_module.EMBLEM, task.actions)

    def test_reuses_own_build(self):
        texts = ['编辑', '完成调整', '空白方案', '新建方案', '请选择残象徽记']
        for slot, reused in (('04', True), ('01', False)):      # 01 is the player's own, with exactly the same dice
            task = SetupTask(texts, equipped=OURS, _auto_build=OURS, _auto_slot='04')
            task._current_slot = lambda: slot
            task._open_own_build()
            self.assertEqual((task.actions[-1] == setup_module.EMBLEM, '新建方案' in task.actions), (reused, not reused))

    def test_same_slot_with_other_dice_is_not_ours(self):
        # The player put their own dice into the slot number we remember; it must not be edited
        task = SetupTask(['编辑', '完成调整', '空白方案', '新建方案', '选择残象徽记'], equipped=OURS[1:] + ['靛青方块'], _auto_build=OURS, _auto_slot='04')
        task._current_slot = lambda: '04'
        self.assertEqual(task._open_own_build(), '04')
        self.assertIn('新建方案', task.actions)

    def test_one_misread_name_does_not_disown_the_preset(self):
        task = SetupTask(['编辑', '完成调整', '空白方案', '新建方案', '选择残象徽记'], _auto_build=OURS, _auto_slot='04')
        task._current_slot = lambda: '04'
        reads = [OURS[1:] + ['FhonvSa'], OURS]
        task._cells = lambda: [(n, .1, .27, True) for n in (reads.pop(0) if len(reads) > 1 else reads[0])]
        self.assertEqual(task._open_own_build(), '')
        self.assertNotIn('新建方案', task.actions)

    def equip(self, emblem='深岩徽记', worn=OURS, **config):
        task = SetupTask(**config)
        task._open_own_build, task._use_build = lambda: '01', lambda previous: '02'
        task._pick_emblem = lambda wanted: (emblem, 2)
        task._fill = lambda tab, choose: (OURS, list(worn)) if tab == setup_module.DICE_TAB else (['旧闹钟'], ['旧闹钟'])
        return task

    def test_equip_reports_what_it_could_not_equip(self):
        task = self.equip()
        task._equip('')
        self.assertEqual((task.config['_auto_slot'], task.config['_auto_emblem'], task.config['Emblem Level'], task.config['_auto_build']),
                         ('02', ['深岩徽记', '深岩徽记'], 2, sorted(OURS)))
        for worn in (OURS[:5], OURS[:5] + ['苍白方块']):
            task = self.equip(worn=worn)
            task.game_lang = 'en_US'
            with self.assertRaisesRegex(SetupError, 'Goldvein Square'):
                task._equip('')
            self.assertNotIn('_auto_slot', task.config)
        task = self.equip(emblem='命运徽记', **{'Manfred Emblem Chain': True})
        task._facing_boss = True                    # Locked: the chain must not go on with another emblem
        self.assertRaises(SetupError, task._equip, '')

    def test_picks_the_emblem_or_falls_back(self):
        class Emblems(SetupTask):
            names, at = ['Emblem of Fate', 'Emblem of Bedrock', 'Emblem of Flare'], 0

            def ocr(self, *_, **__): return [SimpleNamespace(name=self.names[self.at]), SimpleNamespace(name='Current Level: 3')]
            def send_key(self, key, **_): self.at = max(0, min(2, self.at + (1 if key == 'd' else -1)))

        for wanted, result in (('热焰徽记', '热焰徽记'), ('深岩徽记', '深岩徽记'), ('灵药徽记', '命运徽记')):
            self.assertEqual(Emblems(['Next', 'Confirm'])._pick_emblem(wanted), (result, 3))

    def test_works_with_english_texts(self):
        page = ['Edit Build', 'Start Challenge', 'Details', 'Edit', 'Confirm', 'Empty Build', 'New Build', 'Select a TD Emblem', 'Use Build']
        task = self.visit(SetupTask(page, tab='简单', Difficulty='Hard'))
        self.assertEqual((task._auto_started, task.warnings), ('困难', []))
        task = SetupTask(page)
        task._current_slot = lambda: '01'
        self.assertEqual((task._open_own_build(), 'New Build' in task.actions), ('01', True))
        for pattern in ENGLISH:                     # Every entry must be a valid pattern
            re.compile(both(pattern))

    def test_messages_are_readable(self):
        task = SetupTask()
        for call in (lambda: task._tap((0, 0, 1, 1), '^开始挑战$'), lambda: task._go((.1, .1), *setup_module.DONE),
                     lambda: task._select_difficulty('困难') if setattr(task, 'layout', TWO) or task.show('简单') is None else None):
            with self.assertRaises(SetupError) as raised:
                call()
            self.assertNotRegex(str(raised.exception), r'[\\^$|?]')
            self.assertRegex(str(raised.exception), 'Start Challenge|Confirm|Hard')

    def test_equips_again_after_auto_loadout_was_off(self):
        config = {'_auto_emblem': ['深岩徽记', '深岩徽记'], '_auto_build': OURS, '_owned_dice': OURS, '_auto_slot': '04'}
        task = self.visit(SetupTask(['装备调整', '开始挑战', '挑战详情'], Difficulty='Easy', **config))
        self.assertTrue(task._needs_equip(''))          # The player may have switched to another preset meanwhile
        chain = SetupTask(['装备调整', '开始挑战', '挑战详情'], tab='简单', **{**config, 'Manfred Emblem Chain': True})
        chain.opponent = '曼弗雷德'
        self.assertEqual(self.visit(chain).config['_auto_emblem'], ['深岩徽记', '深岩徽记'])      # Would equip again after every loss
        self.assertEqual((task.config['_auto_slot'], task.config['_auto_build']), ('04', OURS))

    def test_unreadable_slot_does_not_create_builds(self):
        task = SetupTask(['编辑', '空白方案', '新建方案'])
        task._current_slot = lambda: ''
        with self.assertRaises(SetupError):
            task._open_own_build()
        self.assertNotIn('新建方案', task.actions)

    def test_new_build_must_become_current(self):
        class Builds(SetupTask):
            def __init__(self, lost):
                super().__init__(['编辑', '完成调整', '使用方案'])
                self.lost, self.slot = lost, '01'

            def click(self, *args, **_):
                super().click(*args)
                if self.actions[-1] == '使用方案':
                    self.lost -= 1
                    if self.lost < 0:
                        self.slot = '04'
                        self.texts.discard('使用方案')

            def _current_slot(self): return self.slot

        self.assertEqual(Builds(lost=1)._use_build('01'), '04')
        with self.assertRaises(SetupError):         # Never activated, so the player's number must not be recorded as ours
            Builds(lost=99)._use_build('01')

    def test_reads_current_slot_below_its_tag(self):
        task, seen = SetupTask(['当前使用']), []
        task._has = lambda region, pattern: SimpleNamespace(y=.489 * 1440)
        task.ocr = lambda *_, frame=None, **__: seen.append(frame.shape[:2]) or [SimpleNamespace(name='称03')]
        self.assertEqual(task._current_slot(), '03')
        self.assertEqual(seen, [(round(.639 * 1440) * 3 - round(.579 * 1440) * 3 + 80,
                                 round(.48 * 2560) * 3 - round(.42 * 2560) * 3 + 80)])

    def test_lost_start_click_is_not_recorded(self):
        task = SetupTask(['开始挑战', '挑战详情'], tab='简单')
        task.click = lambda *args, **_: task.actions.append(getattr(args[0], 'text', args))
        task._auto_started = ''
        with self.assertRaises(SetupError):
            task._start_match('简单')
        self.assertEqual((task.actions, task._auto_started), (['开始挑战'] * 3, ''))

    def test_retries_lost_clicks(self):
        class Grid(SetupTask):
            def __init__(self):
                super().__init__()
                self.names = ['苍白方块'] * 3 + ['暗金方块', '翠蓝方块']
                self.on, self.lost = {0, 1}, 1

            def _cells(self):
                return [(n, i / 10, .27, i in self.on) for i, n in enumerate(self.names)]

            def click(self, x, y, **_):
                if y < .25:
                    self.on.discard(round((x - .0265) * 10))
                elif self.lost:
                    self.lost -= 1
                else:
                    self.on.add(round(x * 10))
        grid = Grid()
        grid._replace(lambda names: ['暗金方块', '翠蓝方块', '苍白方块'])
        self.assertEqual(sorted(grid.names[i] for i in grid.on), ['暗金方块', '翠蓝方块', '苍白方块'])

        class OneSlot(Grid):                # Only one slot is unlocked: equip the first and report it truthfully
            def click(self, x, y, **_):
                if y < .25 or not self.on:
                    super().click(x, y)
        slot = OneSlot()
        slot.lost = 0
        self.assertEqual(slot._replace(lambda names: ['暗金方块', '翠蓝方块'])[1], ['暗金方块'])

    def test_waits_for_tab_and_refills(self):
        class Slow(SetupTask):
            # The first click on the tab is lost, and the first attempt misses one die
            def __init__(self):
                super().__init__()
                self.tries, self.fills = 0, 0
                self.frame[:] = 0

            def click(self, *args, **_):
                self.tries += 1
                if self.tries == 2:
                    x = round(setup_module.TAB_CORNER[setup_module.CURIO_TAB] * 2560)
                    self.frame[180:225, x - 20:x + 20] = 255

            def _replace(self, choose):
                self.fills += 1
                return ['旧闹钟', '机兵模型'], ['旧闹钟', '机兵模型'][:self.fills]

        task = Slow()
        self.assertEqual(task._fill(setup_module.CURIO_TAB, lambda names: names)[1], ['旧闹钟', '机兵模型'])
        self.assertEqual((task.tries, task.fills), (2, 2))
        stuck = SetupTask()
        with self.assertRaises(SetupError):
            stuck._open_tab(setup_module.CURIO_TAB)

    def test_cells_ignore_misread_pips(self):
        class Page(SetupTask):
            def ocr(self, *_, **__):
                def box(name, x, y):
                    return SimpleNamespace(name=name, center=lambda: (x * 2560, (y + .066) * 1440))
                return [box('翠蓝方块', .08, .27), box('New', .08, .3), box('000', .15, .42), box('铸铁方块.', .15, .27)]
        self.assertEqual([c[0] for c in SetupMixin._cells(Page())], ['翠蓝方块', '铸铁方块·二'])

    def test_tells_tiers_apart_by_colour(self):
        """Names are all cut off as "Amethyst ..."; a purple strip means tier I, a blue one tier II."""
        class Page(SetupTask):
            def ocr(self, *_, **__):
                return [SimpleNamespace(name=name, center=lambda x=x: (x * 2560, .33 * 1440)) for name, x in (
                    ('Amethyst ...', .08), ('Amethyst', .148), ('Laurel Sq..', .216), ('Obsidian S.', .284))]
        page = Page()
        for x, colour in ((.08, (251, 91, 197)), (.148, (251, 150, 80)), (.216, (107, 92, 252)), (.284, (251, 91, 197))):
            page.frame[round(.314 * 1440):round(.317 * 1440), round((x - .03) * 2560):round((x + .03) * 2560)] = colour
        self.assertEqual([c[0] for c in SetupMixin._cells(page)], ['紫晶方块·一', '紫晶方块·二', '桂冠方块', '黑曜方块'])

    def test_finds_dice_beyond_first_page(self):
        class Bag(SetupTask):
            """4 columns, 4 rows per page, 2 rows per scroll."""
            def __init__(self, names, on):
                super().__init__()
                self.names, self.on, self.top = names, set(on), 0

            def _cells(self):
                rows = range(self.top, self.top + 4)
                return [(self.names[r * 4 + c], setup_module.COLUMNS[c], .27 + .15 * (r - self.top), r * 4 + c in self.on)
                        for r in rows for c in range(4) if r * 4 + c < len(self.names)]

            def scroll(self, x, y, count):
                last = max(0, -(-len(self.names) // 4) - 4)
                self.top = min(last, max(0, self.top + (2 if count < 0 else -2)))

            def click(self, x, y, **_):
                off = min(setup_module.COLUMNS, key=lambda c: abs(c - x)) != x
                if off:
                    x, y = x - .0265, y + .056
                index = (self.top + round((y - .27) / .15)) * 4 + min(range(4), key=lambda c: abs(setup_module.COLUMNS[c] - x))
                (self.on.discard if off else self.on.add)(index)

        names = [f'方块{i:02}' for i in range(22)]
        bag = Bag(names, [0, 1, 2, 3, 4, 5])
        wanted = ['方块21', '方块03', '方块18', '方块00', '方块10', '方块20']
        found, worn = bag._replace(lambda seen: wanted)
        self.assertEqual(found, names)
        self.assertEqual(sorted(worn), sorted(wanted))
        self.assertEqual(sorted(names[i] for i in bag.on), sorted(wanted))

        class Slippery(Bag):                # Every other scroll is lost, which must not be taken for the bottom
            tries = 0

            def _scroll_grid(self, direction, amount=4):
                self.tries += 1
                if self.tries % 2:
                    super()._scroll_grid(direction, amount)

        names = [f'方块{i:02}' for i in range(40)]
        self.assertEqual(Slippery(names, [0])._replace(lambda seen: [])[0], names)

        # The top row is cut off after scrolling by half a row, so only three rows are readable
        class HalfRow(Bag):
            def _cells(self): return super()._cells()[4 if self.top else 0:]

            def scroll(self, x, y, count):
                last = max(0, -(-len(self.names) // 4) - 4)
                self.top = min(last, max(0, self.top + (1 if count < 0 else -1)))

            def _scroll_grid(self, direction, amount=4): self.scroll(0, 0, direction)

        self.assertEqual(HalfRow(names, [0])._replace(lambda seen: [])[0], names)

        class Blurry(Bag):                  # Misses one cell on each page, but must never count a die twice
            reads = 0

            def _cells(self):
                self.reads += 1
                cells = super()._cells()
                del cells[self.reads * 5 % len(cells)]
                return cells

        found = Blurry(names, [0])._replace(lambda seen: [])[0]
        self.assertEqual(len(found), len(set(found)))
        self.assertGreater(len(found), 36)

    def test_unequips_again_when_a_click_is_lost(self):
        class Sticky(SetupTask):
            on, taps = {'甲方块', '乙方块'}, 0

            def _cells(self): return [(n, x, .27, n in self.on) for n, x in (('甲方块', .0797), ('乙方块', .1477))]

            def click(self, x, *_, **__):
                self.taps += 1
                if self.taps != 2:          # The second click is lost
                    self.on = self.on - {'甲方块' if x < .12 else '乙方块'}

        task = Sticky()
        self.assertEqual([cell[3] for cell in task._unequip()], [False, False])
        self.assertEqual(task.taps, 3)

    def test_clicks_again_when_page_does_not_change(self):
        class Slow(SetupTask):
            def click(self, *args, **_):
                super().click(*args)
                if len(self.actions) == 3:
                    self.texts.add('完成调整')
        task = Slow(['编辑'])
        task._go((setup_module.MAIN_BUTTON, '编辑'), *setup_module.DONE)
        self.assertEqual(task.actions, ['编辑'] * 3)
        with self.assertRaises(SetupError):
            SetupTask(['编辑'])._go((setup_module.MAIN_BUTTON, '编辑'), *setup_module.DONE)

    def test_skips_when_already_best(self):
        config = {'_auto_emblem': ['深岩徽记', '深岩徽记'], '_auto_build': OURS, '_owned_dice': OURS + ['苍白方块'] * 6 + ['靛青方块']}
        self.assertFalse(SetupTask(**config)._needs_equip(''))
        self.assertTrue(SetupTask(['已解锁新装备'], **config)._needs_equip(''))
        again = SetupTask(['已解锁新装备'], **config)
        again._returning = True                 # Reopened by the chain, so no new scan for new items
        self.assertFalse(again._needs_equip(''))
        self.assertTrue(SetupTask(**config)._needs_equip('选取方块时若选取了偶数个方块，将受到444点「伤害」。'))
        self.assertTrue(SetupTask()._needs_equip(''))
        self.assertTrue(SetupTask(Emblem='Emblem of Resound', **config)._needs_equip(''))
        curios = {'_auto_curios': ['仿制长剑'], '_owned_curios': ['仿制长剑', '机兵模型']}
        five = '所有掷出的「5点」均会变为「6点」。'
        self.assertTrue(SetupTask(**config, **curios)._needs_equip(five))
        self.assertFalse(SetupTask(**config, **{**curios, '_auto_curios': ['机兵模型']})._needs_equip(five))

    def test_prepares_once_per_visit_and_reports_problems(self):
        task = SetupTask(['装备调整', '开始挑战'], tab='简单', Difficulty='Easy')
        with mock.patch.object(setup_module.time, 'time') as now:
            for t in np.arange(100, 110, .4):
                now.return_value = t
                task._prepare()
            self.assertEqual(task.actions.count('开始挑战'), 1)
            manual = SetupTask(['装备调整', '开始挑战'], tab='简单', Difficulty='Manual Start')
            broken = SetupTask(['装备调整'], tab='简单', Difficulty='Easy')
            other = SetupTask(['开始挑战'], tab='简单', Difficulty='Easy')       # Other modes may also have a page with this title
            for t in np.arange(200, 210, .4):
                now.return_value = t
                manual._prepare()
                broken._prepare()
                other._prepare()
            self.assertEqual((manual.actions, len(broken.warnings), other.actions), ([], 1, []))
            broken.texts.add('开始挑战')
            # After handing over, returning from a long visit to the loadout must not start the match
            now.return_value = 300
            broken._prepare()
            now.return_value = 302
            broken._prepare()
            self.assertEqual(broken.actions, [])


    def test_never_starts_a_duel(self):
        # A lost Duel costs caps, so an unknown value must be left to the player
        with mock.patch.object(setup_module.time, 'time') as now:
            for value in ('duel', '对决', '', None):
                task = SetupTask(['装备调整', '开始挑战'], tab='对决', Difficulty=value)
                for t in np.arange(100, 105, .4):
                    now.return_value = t
                    task._prepare()
                self.assertEqual((task._prepared, task.actions), (True, []))

    def visit(self, task):
        with mock.patch.object(setup_module.time, 'time') as now:
            for t in np.arange(100, 105, .4):
                now.return_value = t
                task._prepare()
        return task

    def test_hard_then_duel_picks_what_is_left(self):
        for layout, beaten, started in ((THREE, ('简单',), '困难'), (THREE, ('简单', '困难'), '对决'),
                                        (TWO, ('简单',), '对决'), (THREE, tuple(THREE), None)):
            for tab in layout:
                task = self.visit(SetupTask(['装备调整', '开始挑战', '挑战详情'], tab=tab, layout=layout, beaten=beaten,
                                            **{ROW: True, 'Difficulty': 'Easy'}))
                self.assertEqual((getattr(task, '_auto_started', None), task.warnings), (started, []), (tab, beaten))
                self.assertEqual('开始挑战' in task.actions, bool(started))

    def test_misread_tabs_never_lead_to_a_duel(self):
        """A tab that is not read once must not pass for a missing or unbeaten one."""
        class Flaky(SetupTask):
            reads, missing, drops = 0, '', ()

            def ocr(self, *region, **kwargs):
                boxes = super().ocr(*region, **kwargs)
                if region[:2] == (.28, .66):
                    self.reads += 1
                    if self.reads in self.drops:
                        boxes = [box for box in boxes if self.missing not in box.name]
                return boxes

        texts = ['装备调整', '开始挑战', '挑战详情']
        for beaten, missing, started in ((('简单',), '困难', '困难'), (tuple(THREE), '对决', None), (('简单', '困难'), '困难', '对决')):
            for drops in ((1,), (2,), (3,), (4,), (1, 2), (2, 3), (1, 3, 5)):
                task = Flaky(texts, tab='简单', beaten=beaten, **{ROW: True})
                task.missing, task.drops = missing, drops
                self.visit(task)
                self.assertEqual(getattr(task, '_auto_started', None), started, (missing, drops))
        task = Flaky(texts, tab='简单', beaten=('简单',), **{ROW: True})
        task.missing, task.drops = '困难', range(1, 99)         # Never read: hand over to the player
        self.visit(task)
        self.assertEqual((task.actions, len(task.warnings)), ([], 1))

    def test_a_check_missed_once_does_not_lead_to_a_duel(self):
        for missed in range(1, 7):
            task = SetupTask(['装备调整', '开始挑战', '挑战详情'], tab='简单', beaten=tuple(THREE), **{ROW: True})
            calls, real = [], task._has_check
            task._has_check = lambda frame, right: calls.append(right) or len(calls) != missed and real(frame, right)
            self.visit(task)
            self.assertNotIn('开始挑战', task.actions, missed)

    def test_duel_needs_a_name_and_the_switch(self):
        texts = ['装备调整', '开始挑战', '挑战详情']
        task = SetupTask(texts, beaten=('简单', '困难'), **{ROW: True})
        task.opponent = ''                          # Might be someone already beaten
        self.visit(task)
        self.assertEqual((task.actions, len(task.warnings)), ([], 1))
        task = SetupTask(texts, beaten=('简单', '困难'), **{ROW: True, 'Auto Loadout': True})
        task._needs_equip = lambda effect: task.config.update({ROW: False})     # Turned off during the setup
        self.visit(task)
        self.assertNotIn('开始挑战', task.actions)
        task = SetupTask(texts, tab='简单', **{'Difficulty': 'Duel', 'Auto Loadout': True})
        task._needs_equip = lambda effect: task.config.update({'Difficulty': 'Hard'})
        self.visit(task)
        self.assertNotIn('开始挑战', task.actions)

    def test_does_not_replay_hard_when_its_check_is_not_recognised(self):
        task = SetupTask(['装备调整', '开始挑战', '挑战详情'], beaten=('简单',), **{ROW: True})
        task._opponent = task._row_name = 'Mimi'
        task._chain_until = 10 ** 10                # Returning after a win on Hard
        self.assertEqual(self.visit(task)._auto_started, '对决')

    def test_asks_before_wagering_again_after_a_lost_or_interrupted_duel(self):
        config = {ROW: True, 'Duel Wager': 'Maximum'}

        def open_page(opponent='Mimi', **changes):
            """A new task with the same saved settings, as after a restart."""
            task = SetupTask(['装备调整', '开始挑战', '挑战详情'], tab='简单', beaten=('简单', '困难'), **{**config, **changes})
            task.opponent = opponent
            self.visit(task)
            config.update({key: value for key, value in task.config.items() if key.startswith('_')})
            return task

        self.assertEqual(open_page()._auto_started, '对决')          # Then the game or the tool closes before it is over
        again = open_page()
        self.assertEqual((again.actions, len(again.warnings)), ([], 1))
        self.assertEqual(open_page('Mayi')._auto_started, '对决')    # Other opponents are not affected
        self.assertEqual(open_page()._auto_started, '对决')          # The player opened the page once more

        lost = open_page('Dylan')
        self.assertFalse(lost._chain_result(False, '对决'))
        again = open_page('Dylan')
        self.assertEqual((again.actions, len(again.warnings)), ([], 1))
        won = open_page('Dylan')
        self.assertFalse(won._chain_result(True, '对决'))
        self.assertNotIn('dylan', won.config['_duels_open'])
        self.assertEqual(won.config['_duels_won'], ['dylan'])

    def test_direct_duel_checks_the_opponent_before_any_setup(self):
        def open_page(name, pending):
            task = SetupTask(['装备调整', '开始挑战', '挑战详情'], tab='简单', Difficulty='Duel',
                             _duels_open=list(pending))
            task.opponent = name
            return self.visit(task)

        interrupted = open_page('Mimi', ['mimi', 'mayi'])
        self.assertEqual((interrupted.actions, len(interrupted.warnings)), ([], 1))
        self.assertEqual(interrupted.config['_duels_open'], ['mayi'])
        reopened = open_page('Mimi', interrupted.config['_duels_open'])
        self.assertEqual(reopened._auto_started, '对决')
        self.assertEqual(reopened.config['_duels_open'], ['mayi', 'mimi'])

    def test_direct_duel_cannot_wager_without_a_readable_opponent(self):
        for name in ('', '...'):
            with self.subTest(name=name):
                task = SetupTask(['装备调整', '开始挑战', '挑战详情'], Difficulty='Duel', _duels_open=['mimi'])
                task.opponent = name
                self.visit(task)
                self.assertEqual((task.actions, len(task.warnings)), ([], 1))
                self.assertEqual(task.config['_duels_open'], ['mimi'])

    def test_a_duel_that_did_not_start_is_not_held_against_the_opponent(self):
        task = SetupTask(['装备调整', '开始挑战', '挑战详情'], tab='简单', beaten=('简单', '困难'), **{ROW: True})
        task._tap = lambda *_, **__: None               # The button never responds
        self.visit(task)
        self.assertEqual((getattr(task, '_auto_started', None), task.config['_duels_open'], len(task.warnings)), (None, [], 1))

    def test_hard_is_not_affected_by_an_open_duel(self):
        task = SetupTask(['装备调整', '开始挑战', '挑战详情'], tab='简单', beaten=('简单',), **{ROW: True, '_duels_open': ['mimi']})
        self.assertEqual((self.visit(task)._auto_started, task.config['_duels_open']), ('困难', ['mimi']))

    def test_settings_say_what_a_duel_costs(self):
        descriptions = MatchTask().config_description
        for key in (ROW, 'Duel Wager', 'Difficulty'):
            self.assertIn('Old Bottle Caps', descriptions[key])

    def test_never_wagers_twice_on_the_same_opponent(self):
        texts = ['装备调整', '开始挑战', '挑战详情']
        for won, started in ((['mimi'], None), (['mayi'], '对决')):
            task = SetupTask(texts, beaten=('简单', '困难'), **{ROW: True, '_duels_won': won})
            self.assertEqual(getattr(self.visit(task), '_auto_started', None), started)

    def test_wager_follows_the_setting(self):
        for setting, wager in (('Minimum', 5), ('Maximum', 30)):
            for before in (5, 12, 30):
                task = SetupTask(['开始挑战'], tab='对决', **{'Duel Wager': setting})
                task.wager = before
                task._start_match('对决')
                self.assertEqual((task.wager, task.actions[-1]), (wager, '开始挑战'))
        for setting, wager in (('Minimum', 5), ('Maximum', 30)):
            task = SetupTask(['开始挑战'], tab='对决', **{'Duel Wager': setting})
            task.wager, task.panel = 35 - wager, 3      # Appears late, which does not mean there is nothing to wager
            task._start_match('对决')
            self.assertEqual(task.wager, wager)
        task = SetupTask(['开始挑战'], tab='对决', **{'Duel Wager': 'Minimum'})
        task.wager, task.stuck = 30, True       # Rather not start if the wager cannot be changed
        self.assertRaises(SetupError, task._start_match, '对决')
        self.assertNotIn('开始挑战', task.actions)
        task = SetupTask(['开始挑战'], tab='对决')
        task.wager = None                       # Neither the wager nor the caps can be read
        self.assertRaises(SetupError, task._start_match, '对决')
        self.assertNotIn('开始挑战', task.actions)
        task.caps = 0                           # The opponent has no caps left, so there is nothing to wager
        task._start_match('对决')
        self.assertEqual(task.actions, ['开始挑战'])
        beaten = SetupTask(['开始挑战'], tab='对决', beaten=tuple(THREE))
        beaten.wager = None                     # "All rewards obtained" is shown instead of the wager
        beaten._start_match('对决')
        self.assertEqual(beaten.actions, ['开始挑战'])
        beaten = SetupTask(['开始挑战'], tab='对决', beaten=tuple(THREE), **{'Duel Wager': 'Maximum'})
        beaten.panel = 3                        # Beaten, but there still is a wager, which appears late
        beaten._start_match('对决')
        self.assertEqual(beaten.wager, 30)

    def test_reads_the_effect_of_the_chosen_difficulty(self):
        task = SetupTask(['装备调整', '开始挑战', '挑战详情', '丰饶·V'], tab='简单', Difficulty='Hard', **{'Auto Loadout': True})
        seen = []
        task._needs_equip = lambda effect: seen.append(effect)
        self.visit(task)
        self.assertEqual((seen, task.actions[-1]), (['困难的效果'], '开始挑战'))
        self.assertEqual(SetupTask(['挑战详情'])._read_effect(), '')      # Some opponents have no special effect

    def test_starts_without_the_effect_if_it_is_not_needed(self):
        for auto, started in ((False, '简单'), (True, None)):
            task = SetupTask(['装备调整', '开始挑战', '挑战详情', '丰饶·V'], tab='简单', Difficulty='Easy', **{'Auto Loadout': auto})
            task._effect_shown = lambda: None
            self.assertEqual(getattr(self.visit(task), '_auto_started', None), started)

    def test_starts_the_chosen_difficulty(self):
        with mock.patch.object(setup_module.time, 'time') as now:
            for option, name in (('Easy', '简单'), ('Hard', '困难'), ('Duel', '对决')):
                task = SetupTask(['装备调整', '开始挑战'], tab='简单', Difficulty=option)
                for t in np.arange(100, 105, .4):
                    now.return_value = t
                    task._prepare()
                self.assertEqual((task.selected(), task.actions[-1], task._auto_started), ([name], '开始挑战', name))


class ChainTask(ChainMixin):
    def __init__(self, texts=(), world=True, **config):
        self.texts, self.world, self.config = set(texts), world, {'Manfred Emblem Chain': True, **config}
        self.keys, self.logs, self.warnings, self._facing_boss = [], [], [], False
        self._reset_chain()

    def _has(self, region, pattern):
        return next((SimpleNamespace(name=t, x=1780, y=800) for t in self.texts if re.search(both(pattern), t)), None)

    def ocr(self, *_, **__): return []
    def in_team_and_world(self): return self.world
    def send_key(self, key, **_): self.keys.append(key)
    def log_info(self, text, **_): self.logs.append(text)
    def log_warning(self, text, **_): self.warnings.append(text)
    def tr(self, text): return text


class TestChain(unittest.TestCase):
    def test_goes_through_every_emblem_then_turns_off(self):
        task, used = ChainTask(), []
        while task.config['Manfred Emblem Chain']:
            self.assertTrue(task._chain_check_opponent('曼弗雷德'))
            used.append(task._wanted_emblem())
            task._chain_result(True, 'ranked')
        self.assertEqual(tuple(used), CHAIN)
        self.assertEqual((task.config['_chain_done'], task._chain_until), ([], 0))

    def test_repeats_emblem_after_loss_and_gives_up(self):
        task = ChainTask(_chain_done=['深岩徽记'])
        task._chain_check_opponent('曼弗雷德')
        results = [task._chain_result(False, 'ranked') for _ in range(MAX_LOSSES)]
        self.assertEqual(results, [True] * (MAX_LOSSES - 1) + [False])
        self.assertEqual((task._wanted_emblem(), len(task.warnings)), ('灵药徽记', 1))

    def test_only_affects_the_boss(self):
        task = ChainTask(Emblem='Emblem of Bedrock', _chain_done=['深岩徽记'])
        self.assertTrue(task._chain_check_opponent('贝拉克'))        # Opened by the player, so played as usual
        self.assertEqual(task._wanted_emblem(), '深岩徽记')
        self.assertFalse(task._chain_result(True, 'ranked'))
        task.config['Manfred Emblem Chain'] = False
        task._chain_check_opponent('曼弗雷德')
        self.assertEqual(task._wanted_emblem(), '深岩徽记')

    def test_unreadable_name_hands_over_to_the_player(self):
        task = ChainTask()
        self.assertFalse(task._chain_check_opponent(''))
        self.assertEqual((task._facing_boss, len(task.warnings), task.keys), (False, 1, []))
        task.config['Manfred Emblem Chain'] = False
        self.assertTrue(task._chain_check_opponent(''))         # Nothing changes while the chain is off

    def test_only_counts_matches_it_started(self):
        task = ChainTask()
        task._chain_check_opponent('曼弗雷德')
        task._chain_result(True, '')
        self.assertFalse(task.config.get('_chain_done'))

    def test_stops_at_once_when_turned_off(self):
        task = ChainTask()
        task._chain_check_opponent('曼弗雷德')
        task._chain_result(True, 'ranked')
        task.config['Manfred Emblem Chain'] = False
        self.assertFalse(task._chain_return())
        self.assertEqual((task.keys, task._chain_until), ([], 0))

    def test_reopens_and_backs_out_of_wrong_opponent(self):
        task = ChainTask()
        self.assertFalse(task._chain_return())                      # Does nothing in the world normally
        task._chain_check_opponent('曼弗雷德')
        task._chain_result(True, 'ranked')
        task._chain_return()
        task.texts = {'再次挑战'}
        task._chain_return()
        self.assertEqual(task.keys, ['f'])
        self.assertFalse(task._chain_check_opponent('贝拉克'))
        self.assertEqual((task.keys[-1], task._chain_until, len(task.warnings)), ('esc', 0, 1))

    def test_hard_then_duel(self):
        task = ChainTask(**{ROW: True, 'Manfred Emblem Chain': False})
        self.assertTrue(task._chain_check_opponent('"Crafty" Sevigny'))
        self.assertTrue(task._chain_result(False, '困难'))            # Lost, so click Challenge Again
        self.assertFalse(task._chain_result(True, '困难'))
        for prompt in ('Challenge again', 'Start'):                   # The prompt differs between opponents
            task.texts = {prompt}
            self.assertTrue(task._chain_return())                     # Reopen the same opponent
        self.assertEqual(task.keys, ['f', 'f'])
        self.assertTrue(task._chain_check_opponent('Crafty Sevigny'))
        self.assertTrue(task._returning)
        self.assertFalse(task._chain_result(True, '对决'))
        self.assertFalse(task._chain_return())
        self.assertEqual(task.config['_duels_won'], ['craftysevigny'])
        self.assertEqual((len(task.logs), task.warnings), (1, []))

    def test_tells_opponents_apart(self):
        same = chain_module._same
        for one, other, expected in (
                ('Wilderness Wande', 'Wilderness Wanderer', True), ('"Ten-Minute Fix"', '"Ten-Minute Fix" Drez', True),
                ('米米', '米米', True), ('Honest Goldrunner', 'Earnest Goldrunner', False), ('威吉老妈', '威吉老爹', False),
                ('Mama Wedge', 'Papa Wedge', False), ('Vincent Jones', 'Vincent Jonas', True), ('', '米米', False)):
            self.assertEqual(same(one, other), expected, (one, other))
            self.assertEqual(same(other, one), expected, (other, one))

    def test_a_chosen_duel_is_recorded_but_never_replayed(self):
        task = ChainTask(**{'Difficulty': 'Duel', 'Manfred Emblem Chain': False})
        task._chain_check_opponent('Mimi')
        self.assertFalse(task._chain_result(False, '对决'))
        self.assertFalse(task.config.get('_duels_won'))
        self.assertFalse(task._chain_result(True, '对决'))
        self.assertEqual((task.config['_duels_won'], task._chain_return(), task.keys), (['mimi'], False, []))

    def test_lost_duel_is_never_replayed(self):
        task = ChainTask(**{ROW: True, 'Manfred Emblem Chain': False})
        task._chain_check_opponent('米米')
        self.assertFalse(task._chain_result(False, '对决'))
        self.assertFalse(task._chain_return())
        self.assertEqual((task.keys, len(task.warnings)), ([], 1))

    def test_hard_then_duel_stops_when_it_should(self):
        for change, keys, warnings in (('stranger', ['esc'], 1), ('off', [], 0), ('losses', [], 1), ('manual', [], 0)):
            task = ChainTask(**{ROW: True, 'Manfred Emblem Chain': False})
            task._chain_check_opponent('米米')
            if change == 'losses':
                results = [task._chain_result(False, '困难') for _ in range(MAX_LOSSES)]
                self.assertEqual(results, [True] * (MAX_LOSSES - 1) + [False])
            else:
                task._chain_result(True, '' if change == 'manual' else '困难')
            if change == 'stranger':
                self.assertFalse(task._chain_check_opponent('塞维尼'))
            if change == 'off':
                task.config[ROW] = False
            self.assertFalse(task._chain_return(), change)
            self.assertEqual((task.keys, len(task.warnings)), (keys, warnings), change)

    def test_skips_other_people_before_pressing(self):
        task = ChainTask(**{ROW: True, 'Manfred Emblem Chain': False})
        task.width, task.height, task.scroll, task.sleep = 2560, 1440, lambda *_: task.keys.append('scroll'), lambda _: None
        task._chain_check_opponent('Mimi')
        task._chain_result(True, '困难')
        task.texts = {'Challenge again'}
        task.ocr = lambda *_, **__: [SimpleNamespace(name=n, x=x, y=y) for n, x, y in (
            ('Farrah', 1780, 700), ('Brendan', 1785, 750), ('Shorekeeper', 2300, 400), ('Challenge again', 1780, 800))]
        task._chain_return()
        self.assertEqual(task.keys, ['scroll', 'scroll', 'f'])          # Names of the team further right do not count

    def test_presses_f_only_after_talking_to_the_opponent(self):
        task = ChainTask(world=False, **{ROW: True, 'Manfred Emblem Chain': False})
        task._chain_check_opponent('Mimi')
        task._chain_result(True, '困难')
        task.texts = {'Weekly Challenge'}           # A page the player opened
        for _ in range(20):
            self.assertFalse(task._chain_return())
        self.assertEqual(task.keys, [])
        task.texts, task.world = {'Challenge again'}, True
        for _ in range(40):                         # Never opens the page
            task._chain_return()
        self.assertEqual((set(task.keys), len(task.keys), len(task.warnings)), ({'f'}, chain_module.MAX_PRESSES, 1))

    def test_waits_in_place_and_never_walks(self):
        task = ChainTask()
        task._chain_check_opponent('曼弗雷德')
        task._chain_result(True, 'ranked')
        start = task._chain_until - 119
        with mock.patch.object(chain_module.time, 'time') as now:
            for second in range(40):
                now.return_value = start + second
                task._chain_return()
                self.assertEqual(len(task.warnings), int(second > chain_module.ARRIVE))
        self.assertEqual(task.keys, [])


class MatchTask(task_module.SquareUpTask):
    height = 1440
    frame = None        # The real task reads these from the screen; here the test provides them

    def __init__(self, texts=(), dice='', score=0, world=False, frozen=False):
        super().__init__(mock.MagicMock(), None)
        self.config = dict(self.default_config)
        self.texts, self.values, self.score = set(texts), [int(c) for c in dice], score
        self.selected, self.world, self.frozen = set(), world, frozen
        self.allowed = ()
        self.clicks, self.warnings, self.frame, self.lagging = [], [], self, []

    def dice(self, _):
        good = bool(self.selected) and all(self.values[i] in self.allowed for i in self.selected)
        return [SimpleNamespace(value=v, x=i / 10, y=.465, selected=i in self.selected, scoring=i in self.selected and good)
                for i, v in enumerate(self.values)]

    def _has(self, region, pattern):
        for text in self.texts:
            if re.search(both(pattern), text):
                return SimpleNamespace(center=lambda: (2000, 1250), text=text)

    def _number(self, region):
        if region == task_module.ENEMY_HP:
            return 1600
        if self.selected and self.lagging:
            return self.lagging.pop(0)
        return self.score

    def click(self, *args, **kwargs):
        target = getattr(args[0], 'text', args)
        self.clicks.append(target)
        if target in (task_module.REROLL, task_module.END):
            self.texts.discard('选择需要计分的方块')
        elif len(args) == 2 and args[1] == .465 and not self.frozen:
            self.selected ^= {round(args[0] * 10)}

    def in_team_and_world(self): return self.world
    def next_frame(self): return self
    def sleep(self, _): pass
    def wait_until(self, condition, time_out=0): return condition()
    def screenshot(self, *_): pass
    def log_info(self, *_, **__): pass
    def log_warning(self, text, **_): self.warnings.append(text)
    def tr(self, text): return text


class TestRegistration(unittest.TestCase):
    def test_manual_event_after_daily(self):
        from config import config
        from ok.core.task_manager import TaskManager
        from ok.ui.qt.tasks.tasks_page import KIND_ONETIME, matches_filter, task_groups, visible_tasks
        from ok.util.config import Config

        executor = mock.MagicMock()
        manager = TaskManager.__new__(TaskManager)
        manager.task_executor, manager.scene = executor, None
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(Config, 'config_folder', folder):
            # A previously enabled trigger must not start on upgrade.
            saved = {'_enabled': True, 'Difficulty': 'Hard', '_duels_won': ['Mimi']}
            Path(folder, 'SquareUpTask.json').write_text(json.dumps(saved), encoding='utf-8')
            for locale in ('zh_CN', 'zh_TW', 'en_US'):
                manager.app = SimpleNamespace(locale=locale, tr=lambda text: text)
                executor.onetime_tasks = manager.init_tasks(config['onetime_tasks'])
                executor.trigger_tasks = manager.init_tasks(config['trigger_tasks'])
                manual, triggers = visible_tasks(executor)
                daily, square = manual[:2]
                self.assertEqual(type(daily).__name__, 'DailyTask')
                self.assertIsInstance(square, task_module.SquareUpTask)
                self.assertNotIsInstance(square, TriggerTask)
                self.assertFalse(square.enabled)
                self.assertEqual(square.config['Difficulty'], 'Hard')
                self.assertEqual(square.config['_duels_won'], ['Mimi'])
                self.assertEqual(sum(isinstance(t, type(square)) for t in manual), 1)
                self.assertFalse(any(isinstance(t, type(square)) for t in triggers))
                self.assertIn('Event Tasks', task_groups(manual))
                self.assertTrue(matches_filter(square, 'group:Event Tasks', False))
                self.assertTrue(matches_filter(square, KIND_ONETIME, False))
        self.assertNotIn(['src.task.SquareUpTask', 'SquareUpTask'], config['trigger_tasks'])


class MatchTestCase(unittest.TestCase):
    def setUp(self):
        for name, value in (('read_dice', lambda frame: frame.dice(None)), ('read_elixir', lambda frame: 0)):
            patch = mock.patch.object(task_module, name, value)
            patch.start()
            self.addCleanup(patch.stop)


class TestManualRun(MatchTestCase):
    def play(self, task, *screens):
        """Advance the screen only between polls, never during a hand."""
        frames = iter(screens)

        def advance(seconds):
            if seconds != .4:  # Match actions also sleep briefly to let dice and scores settle.
                return
            now.return_value += 1
            screen = next(frames, None)
            self.assertIsNotNone(screen, 'task did not finish on the last screen')
            if screen == 'stop':
                raise TaskDisabledException()
            task.world = screen == 'world'
            task.texts = set() if task.world else set(screen)

        task.sleep = advance
        task.send_key = mock.Mock()
        task.log_info = mock.Mock()
        with mock.patch.object(task_module.time, 'time', return_value=1000) as now:
            task.run()
        task.send_key.assert_not_called()

    def test_delayed_challenge_and_win(self):
        task = MatchTask(world=True)
        task.config['Auto Loadout'] = False
        task._opponent_name = lambda: 'Mimi'
        task._select_difficulty = mock.Mock()
        task._read_effect = lambda: ''
        task._start_match = mock.Mock()
        details = ['挑战详情', '装备调整']
        self.play(task, 'world', ['确定'], ['挑战详情'], details, details, details, [],
                  ['投掷', '查看方块'], [], ['得分统计', '下一步'], [], ['获胜奖励', '确定'])
        task._start_match.assert_called_once_with('简单')
        self.assertIn('Waiting', task.log_info.call_args_list[0].args[0])
        self.assertEqual(task.clicks, [(2000, 1207), '下一步', '确定'])

    def test_mid_match_loss_and_no_replay(self):
        task = MatchTask(['Roll', 'View Squares'])
        self.play(task, [], ['Scoring Stats', 'Challenge Again'], ['Roll', 'View Squares'])
        self.assertEqual(task.clicks, [(2000, 1207)])

    def test_join_during_selection_and_finish(self):
        task = MatchTask(['选择需要计分的方块'], '115556')
        self.play(task, [], ['得分统计', '下一步'], ['下一个对手', '确定'])
        self.assertEqual(task.selected, {0, 1, 2, 3, 4})
        self.assertEqual(task.clicks[-3:], [task_module.END, '下一步', '确定'])

    def test_missing_reward_transition_cannot_start_another_match(self):
        task = MatchTask(['投掷', '查看方块'])
        self.play(task, ['得分统计', '下一步'], *([['投掷', '查看方块']] * 21))
        self.assertEqual(task.clicks, [(2000, 1207), '下一步'])

    def test_leave_results_open(self):
        task = MatchTask(['投掷', '查看方块'])
        task.config['Close Results Screen'] = False
        self.play(task, ['得分统计', '下一步'])
        self.assertEqual(task.clicks, [(2000, 1207)])

    def test_return_to_world_or_details_does_not_start_another_match(self):
        for screen in ('world', ['挑战详情', '装备调整']):
            task = MatchTask(['投掷', '查看方块'])
            task._prepare = mock.Mock()
            self.play(task, screen, ['投掷', '查看方块'])
            task._prepare.assert_not_called()
            self.assertEqual(len(task.clicks), 1)

    def test_cancel_and_restart_wait_for_fresh_match(self):
        task = MatchTask(world=True)
        with self.assertRaises(TaskDisabledException):
            self.play(task, [], ['得分统计', '下一步'], 'stop')
        self.assertEqual(task.clicks, [])
        task.texts = {'投掷', '查看方块'}
        with self.assertRaises(TaskDisabledException):
            self.play(task, 'stop')
        task.texts = {'下一个对手', '确定'}
        self.play(task, 'world', ['投掷', '查看方块'], ['得分统计', '再次挑战'])
        self.assertEqual(task.clicks, [(2000, 1207)] * 2)


class TestMatchStep(MatchTestCase):
    def test_does_nothing_outside_match(self):
        for task in (MatchTask(world=True, texts=['投掷', '查看方块']), MatchTask(), MatchTask(['投掷']),
                     MatchTask(['得分统计', '下一步']), MatchTask(['下一个对手', '确定']), MatchTask(['开始挑战'])):
            self.assertFalse(task._step())
            self.assertEqual(task.clicks, [])

    def test_rolls(self):
        task = MatchTask(['投掷', '查看方块'])
        self.assertTrue(task._step())
        self.assertEqual(len(task.clicks), 1)

    def test_selects_then_ends_or_rerolls(self):
        for dice, kept, button in (('115556', {0, 1, 2, 3, 4}, task_module.END), ('123346', {0}, task_module.REROLL)):
            task = MatchTask(['选择需要计分的方块'], dice)
            self.assertTrue(task._step())
            self.assertEqual(task.selected, kept)
            self.assertEqual(task.clicks[-1], button)

    def test_combo_tutorial_overrides_lethal_bank_after_selection(self):
        task = MatchTask(['选择需要计分的方块', '选取所有方块后，点击重投可触发「连击」'], '223344')
        read = task._number
        task._number = lambda region: 1000 if region == task_module.ENEMY_HP else read(region)
        def highlight(_):
            if len(task.selected) == 6:
                task.score = 1000
                return (*task_module.REROLL, False)
        with mock.patch.object(task_module, 'guided_control', side_effect=highlight):
            self.assertTrue(task._step())
        self.assertTrue(task._combo)
        self.assertEqual(task._turn_score, 1000)
        self.assertEqual(task.clicks[-1], task_module.REROLL)
        self.assertNotIn(task_module.END, task.clicks)

    def test_waits_for_score_animation(self):
        # A score still at 0 or counting up must not be trusted, or 700 points would be rolled again
        for shown in ([], [0, 0, 0, 310, 640, 750, 750], [None] * 9):
            task = MatchTask(['选择需要计分的方块'], '115556')
            task.lagging = shown
            task._step()
            self.assertEqual(task.clicks[-1], task_module.END, shown)

    def test_closes_effect_intro(self):
        task = MatchTask(['特殊效果', '点击任意空白处继续'])
        task.ocr = lambda *_: [SimpleNamespace(name='双方均额外获得一枚', x=1, y=1000)]
        self.assertFalse(task._step())                # Not in a match, so it may belong to another mode
        task._active_until, task._enemy, task._enemy_max = task_module.time.time() + 60, 300, 4000
        self.assertTrue(task._step())
        self.assertEqual((task._enemy, task._enemy_max), (None, 0))     # A new phase has its own HP
        self.assertEqual((task.clicks, task._effect), ([(.5, .95)], '双方均额外获得一枚'))

    def test_guided_hand_requires_a_playable_highlight_and_instruction(self):
        task = MatchTask(['查看方块', '点击一枚方块进行选取'])
        for width, height in ((1920, 1080), (1280, 720)):
            for x, y, allowed in ((.368, .46, True), (.704, .84, True), (.814, .84, True),
                                  (.50, .91, False), (.74, .76, False)):
                frame = np.zeros((height, width, 3), np.uint8)
                task.frame = frame
                cx, cy, r = round(x * width), round(y * height), round(.069 * height)
                cv2.rectangle(frame, (cx-r, cy-r), (cx+r, cy+r), (72, 190, 234), 4)
                self.assertIsNone(task_module.guided_control(frame))
                frame[cy-r-round(.064*height):cy-r-round(.01*height), cx-2*r:cx+2*r] = 255
                task.clicks.clear()
                self.assertEqual(task._follow_guide(), allowed)
                if allowed:
                    self.assertTrue(np.allclose(task.clicks[0], (x, y), atol=.002))
                else:
                    self.assertFalse(task.clicks)
        task.frame = np.zeros((1080, 1920, 3), np.uint8)
        cv2.rectangle(task.frame, (631, 422), (780, 570), (72, 190, 234), 4)
        task.frame[355:408, 339:1072] = 255
        for texts in (['查看方块'], ['点击一枚方块进行选取'], ['开始挑战', '点击开始']):
            task.texts = set(texts)
            self.assertFalse(task._follow_guide())
        task.texts = {'View Squares', 'Select a Square'}
        self.assertTrue(task._follow_guide())

    def test_kept_die_explanation_and_guided_roll(self):
        task = MatchTask(['查看方块', '重投'])
        task.frame = np.zeros((1080, 1920, 3), np.uint8)
        cv2.rectangle(task.frame, (442, 109), (553, 219), (72, 190, 234), 4)
        task.frame[236:306, 93:903] = 255
        self.assertFalse(task._follow_guide())
        task.texts.add('之前已被选取并得分的方块将被置于场外')
        self.assertTrue(task._follow_guide())
        self.assertTrue(np.allclose(task.clicks[0], (.26, .152), atol=.002))
        task.frame.fill(0)
        cv2.rectangle(task.frame, (407, 97), (565, 408), (72, 190, 234), 4)
        task.frame[421:475, 102:870] = 255
        task.texts = {'查看方块', '被置于场外的方块在重投后不能被选取'}
        self.assertTrue(task._follow_guide())
        self.assertTrue(np.allclose(task.clicks[-1], (.253, .234), atol=.002))
        task.frame.fill(0)
        cv2.rectangle(task.frame, (1460, 802), (1667, 1008), (72, 190, 234), 4)
        task.frame[732:788, 1402:1724] = 255
        task.texts = {'查看方块', '点击进行新一轮投掷', '投掷'}
        self.assertIsNotNone(task_module.guided_control(task.frame))
        self.assertFalse(task._follow_guide())

    def test_single_square_score_strip_needs_its_caption(self):
        task = MatchTask(['选择需要计分的方块', '点击方块'])
        task.frame = np.zeros((1080, 1920, 3), np.uint8)
        cv2.rectangle(task.frame, (512, 706), (1405, 792), (72, 190, 234), 4)
        task.frame[633:687, 596:1322] = 255
        self.assertFalse(task._follow_guide())
        task.texts.add('仅有1点和5点的方块能作为「单方块」选取，并获得得分')
        self.assertTrue(task._follow_guide())
        self.assertTrue(np.allclose(task.clicks[0], (.5, .694), atol=.003))
        task.frame[695:815] = 0
        cv2.rectangle(task.frame, (526, 719), (1391, 779), (72, 190, 234), 3)
        self.assertTrue(task._follow_guide())

    def test_guided_turn_total(self):
        task = MatchTask(['选择需要计分的方块', '本回合得分'])
        task.frame = np.zeros((1080, 1920, 3), np.uint8)
        cv2.rectangle(task.frame, (629, 741), (1289, 965), (72, 190, 234), 4)
        task.frame[674:727, 688:1232] = 255
        self.assertFalse(task._follow_guide())
        task.texts.add('此处显示本回合总计获得的「得分」')
        self.assertTrue(task._follow_guide())
        self.assertTrue(np.allclose(task.clicks[0], (.5, .790), atol=.003))

    def test_finishing_prompt_to_left_of_bank(self):
        task = MatchTask(['查看方块', '目前的分数已经足以击败对手，请点击结算'])
        task.frame = np.zeros((1080, 1920, 3), np.uint8)
        cv2.rectangle(task.frame, (1461, 807), (1662, 1003), (72, 190, 234), 4)
        task.frame[878:932, 891:1460] = 255
        self.assertFalse(task._follow_guide())
        task.texts.add('选择需要计分的方块')
        self.assertTrue(task._follow_guide())
        self.assertTrue(np.allclose(task.clicks[0], task_module.END, atol=.003))

    def test_curio_guide_needs_board_caption_and_highlight(self):
        task = MatchTask(['点击「收藏品」，可查看其特性'])
        task.frame = np.zeros((1080, 1920, 3), np.uint8)
        cv2.rectangle(task.frame, (65, 845), (511, 898), (255, 255, 255), -1)
        self.assertFalse(task._follow_guide())
        cv2.rectangle(task.frame, (153, 927), (237, 1009), (72, 190, 234), 4)
        self.assertFalse(task._follow_guide())
        task.texts = {'查看方块'}
        self.assertFalse(task._follow_guide())
        task.texts.add('点击「收藏品」，可查看其特性')
        self.assertTrue(task._follow_guide())
        self.assertTrue(task._follow_guide())
        self.assertEqual(len(task.clicks), 1)
        self.assertTrue(np.allclose(task.clicks[0], (.102, .897), atol=.002))
        task.frame.fill(0)
        cv2.rectangle(task.frame, (1370, 129), (1855, 867), (72, 190, 234), 4)
        cv2.rectangle(task.frame, (1375, 47), (1852, 100), (255, 255, 255), -1)
        task.texts = {'选择需要计分的方块'}
        self.assertFalse(task._follow_guide())
        task.texts.add('收藏品效果')
        self.assertTrue(task._follow_guide())
        self.assertTrue(np.allclose(task.clicks[-1], (.84, .46), atol=.002))

    def test_only_opens_scoring_rules_when_guided(self):
        task = MatchTask(['查看方块', '点击「计分规则」，查看更多得分组合'])
        task.frame = np.zeros((1080, 1920, 3), np.uint8)
        self.assertFalse(task._follow_guide())
        cv2.rectangle(task.frame, (118, 122), (257, 260), (72, 190, 234), 4)
        task.frame[45:99, 65:585] = 255
        self.assertTrue(task._follow_guide())
        self.assertTrue(np.allclose(task.clicks[0], (.098, .177), atol=.002))
        task.texts = {'查看方块', '点击'}
        self.assertFalse(task._follow_guide())
        task.frame.fill(0)
        cv2.rectangle(task.frame, (218, 108), (606, 636), (72, 190, 234), 4)
        task.frame[35:89, 103:722] = 255
        task.texts = {'查看方块', '计分规则'}
        self.assertFalse(task._follow_guide())
        task.texts.add('即可获得对应分数')
        self.assertTrue(task._follow_guide())
        self.assertTrue(np.allclose(task.clicks[-1], (.215, .345), atol=.002))

    def test_intro_before_first_roll(self):
        task = MatchTask(['基本规则', '漂泊者与对手将轮流投掷方块，并通过选择符合「得分组合」的方',
                          '切换至最后一页后可关闭界面', 'D>'])
        self.assertTrue(task._step())
        self.assertFalse(task._step())  # No repeated input if the transition stalls.
        self.assertEqual(task.clicks, ['D>'])
        self.assertFalse(task._active_until)
        task.texts = {'伤害与胜利', '在每回合结算时，将向对手造成与本回合获得分数等量的伤害', '确认'}
        self.assertTrue(task._step())
        self.assertFalse(task._step())
        self.assertEqual(task.clicks, ['D>', '确认'])
        self.assertFalse(task._counted)

    def test_attach_to_final_rules_page_requires_scoring_text(self):
        labels = {'伤害与胜利', '每回合结算时造成与本回合获得分数等量的伤害', '确认'}
        for missing in labels:
            task = MatchTask(labels - {missing} | {'每回合结算时造成伤害', '装备说明'})
            self.assertFalse(task._step())
            self.assertEqual(task.clicks, [])
        task = MatchTask(labels)
        self.assertTrue(task._step())
        self.assertEqual(task.clicks, ['确认'])

    def test_advanced_bust_overlay_needs_matching_frame_title_and_caption(self):
        task = MatchTask(['空掷'])
        task.frame = np.zeros((1080, 1920, 3), np.uint8)
        cv2.rectangle(task.frame, (415, 195), (1477, 837), (72, 190, 234), 4)
        self.assertFalse(task._follow_guide())
        task.frame[104:175, 541:1352] = 255
        self.assertFalse(task._follow_guide())
        task.texts.add('若一次投掷后没有任何能够被选取并得分的方块，将触发「空')
        task.texts.remove('空掷')
        self.assertFalse(task._follow_guide())
        task.texts.add('空掷')
        self.assertTrue(task._follow_guide())
        self.assertFalse(task._follow_guide())
        self.assertEqual(len(task.clicks), 1)
        self.assertTrue(np.allclose(task.clicks[0], (.493, .478), atol=.003))

    def test_bust_clears_turn_points_before_dismissal(self):
        task = MatchTask(['查看方块', '「空掷」时，将清除所有本回合已经获得的分数'], score=100)
        task.frame = np.zeros((1080, 1920, 3), np.uint8)
        cv2.rectangle(task.frame, (629, 741), (1289, 965), (72, 190, 234), 4)
        task.frame[674:727, 688:1232] = 255
        self.assertFalse(task._follow_guide())
        task.score = 0
        self.assertTrue(task._follow_guide())
        self.assertFalse(task._follow_guide())
        self.assertEqual(len(task.clicks), 1)

    def test_select_all_instruction_requires_six_faces_and_progress(self):
        task = MatchTask(['查看方块'])
        task.frame = np.zeros((1080, 1920, 3), np.uint8)
        for x in (663, 769, 875, 980, 1084, 1188):
            task.frame[463:527, x:x + 66] = 190
        task.frame[228:299, 554:1366] = 255
        self.assertFalse(task._follow_guide())
        task.texts.add('所有方块均能组成得分组合，可一次性选取所有方块')
        task.frame[:, 1188:] = 0
        self.assertFalse(task._follow_guide())
        task.frame[463:527, 1188:1254] = 190
        self.assertTrue(task._follow_guide())
        self.assertFalse(task._follow_guide())
        task.frame[:, 663:729] = 0
        task.frame[437:501, 663:729] = 190
        self.assertTrue(task._follow_guide())
        self.assertEqual(len(task.clicks), 2)
        self.assertLess(task.clicks[0][0], task.clicks[1][0])

    def test_combo_explanation_requires_carried_score(self):
        task = MatchTask(['查看方块', '「连击」将重投所有被置于场外的方块'])
        task.frame = np.zeros((1080, 1920, 3), np.uint8)
        task.frame[228:299, 554:1366] = 255
        for x in (663, 769, 875, 980, 1084, 1188):
            task.frame[463:527, x:x + 66] = 190
        self.assertFalse(task._follow_guide())
        task.score = 1000
        self.assertTrue(task._follow_guide())
        self.assertTrue(task._combo)
        self.assertEqual(task._turn_score, 1000)
        self.assertFalse(task._follow_guide())
        self.assertEqual(len(task.clicks), 1)

    def test_advanced_rules_before_roll(self):
        labels = {'空掷与连击', '当投掷结果中不包含任何「得分组合」，且没有因其他规则而可选',
                  '当某次选取后，剩余未选取的方块数量为0时，将触发「连击」。', '确认'}
        task = MatchTask(labels)
        self.assertTrue(task._step())
        self.assertFalse(task._step())
        self.assertEqual(task.clicks, ['确认'])
        self.assertFalse(task._counted)
        for missing in labels:
            with self.subTest(missing=missing):
                task = MatchTask(labels - {missing} | {'其他规则', '方块', '连击'})
                self.assertFalse(task._step())
                self.assertEqual(task.clicks, [])
        task = MatchTask(labels | {'切换至最后一页后可关闭界面'})
        self.assertFalse(task._step())
        self.assertEqual(task.clicks, [])

    def emblem_intro(self, titles=('残象徽记和收藏品',), body=('装备「残象徽记」', '和「收藏品」'), controls=('确认',), extra=()):
        task = MatchTask()
        regions = {
            (.06, .28, .32, .36): titles,
            (.03, .36, .41, .76): body,
            (.44, .88, .56, .95): controls,
        }

        def ocr(*region, match=None):
            texts = regions.get(region, extra)
            return [SimpleNamespace(name=t, text=t) for t in texts if not match or match.search(t)]

        task.ocr = ocr
        task._has = task_module.SquareUpTask._has.__get__(task)
        return task

    def test_emblem_intro_before_roll(self):
        task = self.emblem_intro(extra=('投掷', '查看方块'))
        self.assertTrue(task._step())
        for _ in range(3):
            self.assertFalse(task._step())
        self.assertEqual(task.clicks, ['确认'])
        self.assertFalse(task._counted)
        self.assertFalse(task._active_until)
        del task._has
        task.texts = {'投掷', '查看方块'}
        self.assertTrue(task._step())
        self.assertEqual(task._turn, 1)

    def test_attach_to_emblem_intro(self):
        task = self.emblem_intro(('TD Emblems and Curios',), ('Equip TD Emblems', 'and Curios'), ('Confirm',))
        self.assertTrue(task._intro_rules())
        self.assertFalse(task._intro_rules())
        self.assertEqual(task.clicks, ['Confirm'])

    def test_traditional_chinese_tutorials_and_fix_texts(self):
        # Official zh-Hant title uses 殘像 (残像) and jp2t+t2s maps 連擊 to 联击.
        task = self.emblem_intro(('残像徽记和收藏品',), ('「残像徽记」和「收藏品」', '可在装备介面进行装备'), ('确认',))
        self.assertTrue(task._intro_rules())
        self.assertEqual(task.clicks, ['确认'])

        bust_combo = MatchTask(['空掷与联击', '投掷结果中不包含任何得分组合', '未选取的方块数量为0时，将触发联击', '确认'])
        self.assertTrue(bust_combo._intro_rules())
        self.assertEqual(bust_combo.clicks, ['确认'])

        # fix_texts simplifies raw Traditional Chinese boxes even when ok-script auto_simplify is inactive.
        raw_task = task_module.SquareUpTask.__new__(task_module.SquareUpTask)
        raw_task._executor = SimpleNamespace(config={'ocr': {'auto_simplify': False}}, locale='en_US',
                                             ocr_po_translation=None, text_fix={})
        boxes = [SimpleNamespace(name=t) for t in ('挑戰詳情', '裝備調整', '投擲', '查看方塊', '殘像徽記和收藏品', 'Roll')]
        raw_task.fix_texts(boxes)
        self.assertEqual([b.name for b in boxes], ['挑战详情', '装备调整', '投掷', '查看方块', '残像徽记和收藏品', 'Roll'])

    def test_emblem_intro_requires_unambiguous_evidence(self):
        for titles in ((), ('其他规则',), ('残象徽记和收藏品购买',), ('残象徽记和收藏品', '伤害与胜利')):
            with self.subTest(titles=titles):
                task = self.emblem_intro(titles=titles)
                self.assertFalse(task._step())
                self.assertEqual(task.clicks, [])
        for body in ((), ('装备残象徽记',), ('装备收藏品',), ('残象徽记和收藏品',)):
            with self.subTest(body=body):
                task = self.emblem_intro(body=body)
                self.assertFalse(task._step())
                self.assertEqual(task.clicks, [])
        for controls in ((), ('认',), ('确定',), ('确认购买',), ('确认', '确认'), ('确认', '取消')):
            with self.subTest(controls=controls):
                task = self.emblem_intro(controls=controls)
                self.assertFalse(task._step())
                self.assertEqual(task.clicks, [])
        for extra in ('切换至最后一页后可关闭界面', '取消', '购买', '押注', 'D>'):
            with self.subTest(extra=extra):
                task = self.emblem_intro(extra=(extra, '投掷', '查看方块'))
                task._active_until = task_module.time.time() + 60
                self.assertFalse(task._step())
                self.assertEqual(task.clicks, [])

    def test_emblem_intro_cannot_loop_between_rules_pages(self):
        task = self.emblem_intro()
        task._intro_action = 'next'
        self.assertFalse(task._step())
        self.assertEqual(task.clicks, [])
        task._reset_match()
        self.assertTrue(task._step())
        task._active_until = task_module.time.time() + 60
        self.assertFalse(task._step())
        self.assertEqual(task.clicks, ['确认'])

    def test_unrelated_or_ambiguous_intro_is_ignored(self):
        labels = {'基本规则', '轮流投掷方块，选择得分组合', '切换至最后一页后可关闭界面', 'D>'}
        for missing in labels:
            with self.subTest(missing=missing):
                task = MatchTask(labels - {missing} | {'其他规则', '轮流投掷道具', 'A'})
                self.assertFalse(task._step())
                self.assertEqual(task.clicks, [])
        task = MatchTask(labels | {'确认'})
        self.assertFalse(task._step())
        self.assertEqual(task.clicks, [])

    def test_turns_tutorial_pages(self):
        task = MatchTask(['切换至最后一页后可关闭界面'])
        self.assertFalse(task._step())                # Not in a match, so it belongs to another mode
        task._active_until = task_module.time.time() + 60
        self.assertTrue(task._step())
        self.assertEqual(task.clicks, [(.758, .806)])

    def test_closes_rank_up_result(self):
        task = MatchTask(['获胜奖励', '确定'])
        task._active_until = task_module.time.time() + 60
        self.assertTrue(task._step())
        self.assertEqual(task.clicks, ['确定'])

    def test_boosted_single_squares(self):
        task = MatchTask()
        task.config['Auto Loadout'], task.config['Emblem'] = False, 'Emblem of Fate'
        for task._effect in ('「单方块」对应的「基础分数」提高100%，其他分数组合对应的「基础分数」降低50%。该效果对双方均生效。',
                             'Increase the base points of Single Squares by 100% and reduce that of all other Scoring Hands by 50%.'):
            rules = task._rules()
            points = [score(dice, rules) for dice in ((1,), (5,), (2, 2, 2), (1, 1, 1), (1, 2, 3, 4, 5))]
            self.assertEqual(points, [200, 100, 100, 600, 250])     # Three 1s score more as single dice here

    def test_reads_rules_from_effect_text(self):
        task = MatchTask()
        task._effect = '每次「空掷」时，自身额外受到500点「伤害」。该效果对双方均生效。'
        self.assertEqual((task._rules().bust_cost, sum(task._rules().keep_cost)), (500, 0))
        task._effect = '选取偶数个方块时，自身受到444点「伤害」。'
        self.assertEqual(task._rules().keep_cost, (0, 0, 444, 0, 444, 0, 444, 0, 444))
        policy = task_module.Policy(3000, rules=task._rules())
        self.assertEqual(len(policy.choose([1, 5, 2, 3, 4, 4])[0]) % 2, 1)

    def test_confirms_single_page_tutorial_only_in_match(self):
        task = MatchTask(['深岩徽记', '确认'])
        self.assertFalse(task._step())
        task._active_until = task_module.time.time() + 60
        self.assertTrue(task._step())
        self.assertEqual(task.clicks, ['确认'])

    def test_unknown_hand_does_not_pause_the_executor(self):
        # BaseTask uses _paused for a paused task; reusing the name would stop the task forever
        task = MatchTask(['选择需要计分的方块'], '223346')
        task._step()
        self.assertFalse(task._paused)

    def test_goes_all_in_on_last_turn(self):
        task = MatchTask()
        task._effect = '对局开始4个回合后，我方失败。'
        task._turn = 3
        self.assertFalse(task._rules().all_in)
        task._turn = 4
        self.assertTrue(task._rules().all_in)

    def test_stops_at_damage_cap(self):
        task = MatchTask()
        task._effect = '对手单次受到的「伤害」大于阶段内总「生命值」的25%时，只会受到相当于总「生命值」25%的伤害'
        task._enemy_max = 3400
        self.assertEqual(task._policy(3400).target, 850)
        self.assertEqual(task._policy(300).target, 300)

    def test_low_health_makes_self_damage_deadly(self):
        task = MatchTask()
        task._effect = '选取「同点」、「三对」和「对子」时，自身受到100点「伤害」。'
        for own, cost in ((None, 100), (101, 100), (100, task_module.DEADLY), (45, task_module.DEADLY)):
            task._own = own
            self.assertEqual(task._rules().group_cost, cost)

    def test_gambles_only_when_about_to_lose(self):
        task = MatchTask()
        for turn, own in enumerate((6500, 5900, 5200, 5200, 4500), 1):
            for _ in range(2):              # Several choices per turn, but recorded once
                task._turn, task._own = turn, own
                task._track_hits()
        self.assertEqual(task._hits, [600, 700, 0, 700])
        busted = MatchTask()
        # Turns 2 and 3 were busts, so 3300 is the damage of three turns
        for busted._turn, busted._own in ((1, 6500), (4, 3200)):
            busted._track_hits()
        self.assertEqual(busted._hits, [1100] * 3)
        for own, enemy, expected in ((4500, 1000, False), (600, 1000, True), (600, 5000, False), (700, 1000, False), (None, 1000, False)):
            task._own, task._enemy = own, enemy
            self.assertEqual(task._rules().all_in, expected, (own, enemy))
        task._own, task._own_max, task._enemy = 1800, 6500, 1000
        self.assertFalse(task._rules().all_in)
        task._effect = 'If your HP falls below 20%, you lose the match.'
        self.assertTrue(task._rules().all_in)          # Only 500 HP left before losing
        task._effect = ''
        task._own, task._enemy, task._hits = 100, 1000, [600]       # One hit is not enough to judge
        self.assertFalse(task._rules().all_in)

    def test_keeps_the_last_hp_when_unreadable(self):
        task = MatchTask(['选择需要计分的方块'], '123346')
        shown, read = [45, None, 65000], task._number
        task._number = lambda region: shown.pop(0) if region == task_module.OWN_HP else read(region)
        for _ in range(3):
            task.texts, task.selected = {'选择需要计分的方块'}, set()
            task._step()
            self.assertEqual((task._own, task._own_max), (45, 45))      # A misread must not count either

    def test_falls_back_to_the_effect_read_before_the_match(self):
        task = MatchTask()
        task._known_effect = 'Take 444 damage when keeping an even number of Squares.'
        self.assertEqual(task._rules().keep_cost[2], 0)                 # Started by the player, maybe on another difficulty
        task._auto_started = '困难'
        self.assertEqual(task._rules().keep_cost[2], 444)
        task._effect = 'You lose the match after 4 turns.'              # The one shown in the match counts
        self.assertEqual(task._rules().keep_cost[2], 0)

    def test_forgets_the_effect_in_the_world_but_not_while_loading(self):
        task = MatchTask(world=True)
        task._known_effect, task._auto_started, task._active_until = 'You lose the match after 4 turns.', '困难', 5
        task._started_at = task_module.time.time() - 3
        self.assertFalse(task._step())                                    # A glimpse of the world before the match appears
        self.assertEqual((task._auto_started, task._active_until), ('困难', 5))
        task._started_at -= 60
        task._step()
        self.assertEqual((task._known_effect, task._auto_started, task._active_until), ('', '', 0))

    def test_a_bust_costs_nothing_on_the_last_turn(self):
        task = MatchTask()
        task._own, task._turn = 300, 4
        task._effect = '每次「空掷」时，自身额外受到500点「伤害」。对局开始4个回合后，我方失败。'
        self.assertEqual((task._rules().bust_cost, task._rules().all_in), (0, True))
        task._turn = 3
        self.assertEqual(task._rules().bust_cost, task_module.DEADLY)

    def test_leaves_other_pages_with_the_same_title_alone(self):
        task = MatchTask(['Equipment Details'])
        self.assertFalse(task._step())
        self.assertEqual(task._active_until, 0)

    def test_chains_go_on_without_closing_results_otherwise(self):
        for row, started, clicks in ((True, '困难', 1), (True, '', 0), (True, 'ranked', 0), (False, '困难', 0)):
            task = self.lose_to_boss(started, ('得分统计', '下一步'))
            task.clicks.clear()
            task.config.update({'Close Results Screen': False, 'Manfred Emblem Chain': False, ROW: row})
            task._counted, task._facing_boss, task._opponent = False, False, 'Mimi'
            task._step()
            self.assertEqual((len(task.clicks), task._row_name), (clicks, 'Mimi' if clicks else ''))

    def test_switches_slow_speed_to_fast(self):
        task = MatchTask(['投掷', '查看方块', '1.0X'])
        task._step()
        self.assertEqual(task.clicks, ['1.0X'])
        task.texts = {'投掷', '查看方块', '2.0X'}
        task._step()
        self.assertEqual(len(task.clicks), 2)
        self.assertNotIn('2.0X', task.clicks)

        stubborn = MatchTask(['投掷', '查看方块', '1.0X'])         # Stops clicking even if nothing happens
        for _ in range(3):
            stubborn._step()
        self.assertEqual((stubborn.clicks.count('1.0X'), len(stubborn.clicks)), (2, 3))

        off = MatchTask(['投掷', '查看方块', '1.0X'])
        off.config['Switch to 2x Speed'] = False
        off._step()
        self.assertNotIn('1.0X', off.clicks)

    def test_emblem_ignored_by_opponent(self):
        task = MatchTask()
        task.config['Emblem Level'] = 3
        self.assertEqual((task._rules().one, task._rules().combo), (150, 450))
        task._effect = '对手无视我方装备的「残象徽记」和「收藏品」效果。'
        self.assertEqual((task._rules().one, task._rules().combo), (100, 0))

    def test_probes_hands_allowed_by_emblem(self):
        task = MatchTask(['选择需要计分的方块'], '223346')          # The Elixir Number is 4, so only the 4 can be kept
        task.allowed = (4,)
        self.assertTrue(task._step())
        self.assertEqual((task.selected, task.clicks[-1]), ({4}, task_module.REROLL))

    def test_elixir_triggers_run_out(self):
        task = MatchTask(['选择需要计分的方块'], '666612')
        task.config['Emblem'] = 'Emblem of Elixir'
        with mock.patch.object(task_module, 'read_elixir', lambda frame: 6):
            self.assertEqual(task._rules().free, 0)
            task._step()
            self.assertLess(task._elixir_left, 4)
            task._elixir_left = 0
            self.assertEqual(task._rules().free, 0)

    def test_flare_blazing_state(self):
        task = MatchTask(['选择需要计分的方块', '3/7'], '115556')
        task.config['Emblem'] = 'Emblem of Flare'
        task._step()
        self.assertEqual((task._blazing, task._rules().roll_gain), (False, 0))
        task = MatchTask(['选择需要计分的方块', '7/7'], '115556')
        task.config['Emblem'] = 'Emblem of Flare'
        task._step()
        self.assertEqual((task._blazing, task._rules().roll_gain), (True, 84))
        self.assertEqual(task.clicks[-1], task_module.REROLL)        # Normally banks at 700, but must go on here

    def test_rematch_starts_clean(self):
        task = MatchTask(['挑战详情', '装备调整'])
        task._turn, task._enemy_max, task._size, task._counted = 5, 9999, 7, True
        task._prepared = True
        task._step()
        self.assertEqual((task._turn, task._enemy_max, task._size, task._counted), (0, 0, 6, False))

    def test_counts_a_turn_once(self):
        task = MatchTask(['投掷', '查看方块'], '115556')
        task._step()
        task._step()                                  # The first click is lost
        task.texts = {'选择需要计分的方块'}
        task._step()
        self.assertEqual(task._turn, 1)

    def test_counts_turns_that_bust_at_once(self):
        with mock.patch.object(task_module.time, 'time') as now:
            task = MatchTask(['投掷', '查看方块'])
            for turn in range(1, 5):                # Busts on the first roll: no choice is offered and the opponent is next
                now.return_value = 1000 + 20 * turn
                task._step()
                self.assertEqual(task._turn, turn)

    def lose_to_boss(self, started, texts=('得分统计', '再次挑战')):
        task = MatchTask(texts)
        task.config['Manfred Emblem Chain'] = True
        task._facing_boss, task._auto_started = True, started
        task._active_until = task_module.time.time() + 60
        task._number = lambda region: 0
        for _ in range(5):
            task._step()
        return task

    def test_chain_retries_but_never_replays_paid_duels(self):
        for started in ('简单', 'ranked'):             # The page did not change, so the click was lost and is repeated
            self.assertEqual(self.lose_to_boss(started).clicks, ['再次挑战'] * 5)
        task = self.lose_to_boss('')                 # Started by the player, so it may be a Duel that costs caps
        self.assertEqual((task.clicks, len(task.warnings)), ([], 1))
        self.assertEqual(self.lose_to_boss('简单')._chain_losses, 1)      # The same results screen is counted once

    def test_win_goes_to_the_next_page(self):
        task = self.lose_to_boss('ranked', ('得分统计', '下一步', '再次挑战'))
        self.assertEqual(set(task.clicks), {'下一步'})
        self.assertEqual(len(task.config['_chain_done']), 1)

    def test_details_page_forgets_who_started_the_last_match(self):
        task = MatchTask(['挑战详情', '装备调整'])
        task._prepared, task._auto_started = True, '简单'
        task._step()
        # The player adjusts the loadout; still the same visit
        self.assertEqual((task._prepared, task._auto_started), (True, ''))
        task._in_match = True
        task._step()
        self.assertFalse(task._prepared)                                        # Back after a match

    def test_undoes_wrong_selection(self):
        task = MatchTask(['选择需要计分的方块'], '115556')
        task.selected = {5}
        task._step()
        self.assertEqual(task.selected, {0, 1, 2, 3, 4})

    def test_leaves_unknown_hand_to_player(self):
        for task in (MatchTask(['选择需要计分的方块'], '223346'), MatchTask(['选择需要计分的方块'], '115556', frozen=True)):
            self.assertFalse(task._step())
            count = len(task.clicks)
            self.assertFalse(task._step())
            self.assertEqual((len(task.warnings), len(task.clicks)), (1, count))
            self.assertNotIn(task_module.END, task.clicks)
            self.assertNotIn(task_module.REROLL, task.clicks)

    def test_closes_result_only_after_match(self):
        task = MatchTask(['投掷', '查看方块'])
        task._step()
        task.texts = {'得分统计', '下一步'}
        self.assertTrue(task._step())
        task.texts = {'下一个对手', '确定'}
        self.assertTrue(task._step())
        self.assertEqual(task.clicks[1:], ['下一步', '确定'])
        task.config['Close Results Screen'] = False
        self.assertFalse(task._step())


class TestTranslations(unittest.TestCase):
    def texts(self):
        """Texts in the settings, plus every self.tr('...') in the code."""
        task = MatchTask()
        found = {task.name, task.group_name, task.description, *task.config_description, *task.config_description.values(),
                 *(key for key in task.default_config if not key.startswith('_'))}
        for kind in task.config_type.values():
            found.update(kind['options'])
        root = Path(task_module.__file__).parent
        for path in (root / 'SquareUpTask.py', *(root / 'square_up').glob('*.py')):
            for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
                if isinstance(node, ast.Call) and getattr(node.func, 'attr', '') == 'tr' and isinstance(node.args[0], ast.Constant):
                    found.add(node.args[0].value)
        return found

    def test_every_text_is_english_and_translated(self):
        texts = self.texts()
        self.assertEqual([t for t in texts if re.search('[一-龥]', t)], [])
        catalogs = [p for p in (Path(__file__).parents[1] / 'i18n').glob('*/LC_MESSAGES/ok.mo')
                    if p.parent.parent.name != 'en_US']
        self.assertGreaterEqual(len(catalogs), 5)
        for path in catalogs:
            with path.open('rb') as file:
                catalog = gettext.GNUTranslations(file)
            for text in texts:
                translated = catalog.gettext(text)
                self.assertNotEqual(translated, text, (path, text))
                self.assertEqual(sorted(re.findall(r'{\w+}', translated)), sorted(re.findall(r'{\w+}', text)))

    def test_offered_difficulties(self):
        self.assertEqual(MatchTask().config_type['Difficulty']['options'], ['Manual Start', 'Easy', 'Hard', 'Duel'])
        self.assertEqual(MatchTask().config['Difficulty'], 'Easy')          # A Duel only starts if the player asks for it


if __name__ == '__main__':
    unittest.main()
