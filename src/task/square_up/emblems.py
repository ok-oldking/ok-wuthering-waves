"""How TD Emblems change the scoring rules. The others (Elixir, Flare, Everlight, Fate) use the basic rules; bonuses come
from the score on screen."""
DEFAULT = '深岩徽记'
# Name on the Chinese screen -> option in the settings (official English name)
EMBLEMS = {
    DEFAULT: 'Emblem of Bedrock', '灵药徽记': 'Emblem of Elixir', '聚响徽记': 'Emblem of Resound',
    '共舞徽记': 'Emblem of Ensemble', '热焰徽记': 'Emblem of Flare', '不夜徽记': 'Emblem of Everlight',
    '命运徽记': 'Emblem of Fate'}

PAIRS = (350, 100, 120, 150, 200, 250)      # Emblem of Resound: points for a pair of 1 to 6, from the in-game score table
# Emblem of Ensemble: length of a run -> points, wherever it starts, from the in-game score table
RUNS = {3: 600, 4: 750, 5: 900, 6: 1250}


def emblem_rules(name, level):
    if name == '深岩徽记':
        return {'one': 150, 'five': 75, 'big': 1.2 if level >= 2 else 1., 'combo': 450 if level >= 3 else 0}
    if name == '聚响徽记':
        return {'groups': False, 'pairs': PAIRS, 'pairs_bonus': 1.1 if level >= 2 else 1.,
                'only_pairs': 50 if level >= 3 else 0}
    if name == '共舞徽记':
        bonus = 1.2 if level >= 2 else 1.
        return {'groups': False, 'straights': tuple(
            (tuple(int(start <= i < start + size) for i in range(6)), points * bonus)
            for size, points in RUNS.items() for start in range(7 - size))}
    return {}
