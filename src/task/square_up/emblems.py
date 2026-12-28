"""残象徽记对计分规则的影响。没列出的（灵药、热焰、不夜、命运）沿用基础计分，额外加成以屏幕上的分数为准。"""
DEFAULT = '深岩徽记'
# 游戏画面上的名字 -> 设置里的选项（英文客户端的官方名称）
EMBLEMS = {
    DEFAULT: 'Emblem of Bedrock', '灵药徽记': 'Emblem of Elixir', '聚响徽记': 'Emblem of Resound',
    '共舞徽记': 'Emblem of Ensemble', '热焰徽记': 'Emblem of Flare', '不夜徽记': 'Emblem of Everlight',
    '命运徽记': 'Emblem of Fate'}

PAIRS = (350, 100, 120, 150, 200, 250)      # 聚响徽记：一对 1～6 的分数（对局计分表）
# 共舞徽记：几个连续点数 -> 分数，从哪个点数开始都行（对局计分表）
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
