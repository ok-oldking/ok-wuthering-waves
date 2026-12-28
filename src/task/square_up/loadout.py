"""配装推荐：按对手的规则和使用的徽记，从玩家已解锁的物品里挑。"""
import re
import unicodedata

from src.task.square_up.effects import parse_effect

# 游戏内说明核对过的物品，按深岩徽记下的模拟得分从高到低；没列出的方块排在苍白方块之前
DICE = {
    '暗金方块': '投掷后复制另一个方块的点数，本回合连击后失效',
    '瑰盐方块·一': '用在顺子或单方块时 +75 分',
    '翡翠方块·一': '选取 1、5 点时 +50 分',
    '翠蓝方块': '1、3、5 点各 23.3%，其余各 10%',
    '青金方块·一': '额外获得点数×10 的分数',
    '铸铁方块·一': '用在对子、三对或同点时 +75 分',
    '暗绿方块': '1、5 点各 22.5%，其余各 13.8%',
    '黑曜方块': '装备两个时，有 50% 概率掷出相同点数',
    '铸铁方块·二': '用在对子、三对或同点时 +50 分',
    '瑰盐方块·二': '用在顺子或单方块时 +50 分',
    '乌木方块': '本次保留个数为偶数时，基础分 +10%',
    '深空方块': '所在组合里没有 1、5 点时 +100 分',
    '靛青方块': '本次保留个数为奇数时，基础分 +10%',
    '青金方块·二': '额外获得点数×6 的分数',
    '橙红方块': '重投时必定和上次点数不同',
    '桂冠方块': '选取 2、3、4、6 点时 +100 分',
    '翡翠方块·二': '选取 5 点时 +50 分',
    '紫晶方块·二': '装备两个时，必定掷出不同点数',
    '紫晶方块·一': '装备两个时，有 50% 概率掷出相邻点数',
    '铅灰方块': '只组成对子、三对或同点时恢复 100 血',
    '深紫方块': '一起选取的点数都不重复时恢复 100 血',
    '浅绿方块': '2、4、6 点各 23.3%，其余各 10%',
    '深黄方块': '重投时必定和上次点数相同，每回合一次',
    '灰岩方块·二': '选取时获得 1 点灼热能量（炽炎徽记用）',
    '玛瑙方块·二': '炽炎状态下选取时造成点数×20 的伤害（炽炎徽记用）',
    '星痕方块': '掷出 1 时可当任意点数，每回合一次；策略还不会用，按普通方块算',
    '烟色方块': '装备两个时，点数和必定为 7；模拟里比普通方块还差',
}
LEGENDARY = {'暗金方块', '桂冠方块', '星痕方块'}          # 只能带一个
PAIRED = {'黑曜方块', '紫晶方块·二', '紫晶方块·一'}                       # 凑齐两个才有用
CURIOS = {
    '旧闹钟': '对子、三对、同点的基础分 +10%',
    '微缩世界': '所有得分 +5%',
    '棱镜碎片': '本回合选取的全是奇数时，结算 +120 分',
    '虹色糖果': '每次投掷 +30 分',
    '赤红钥匙': '一次选取 2 个以内时 +100 分，每回合一次',
    '含虫琥珀': '结算时正好剩 3 个方块则 +150 分',
    '机兵模型': '单方块 1 的基础分 +25',
    '仿制长剑': '单方块 5 的基础分 +25',
    '气泡陷阱': '前两回合得分 +10%',
    '晶体阵列': '本回合选取的全是偶数时，结算 +200 分',
    '单车模型': '顺子的基础分 +10%',
    '愚人之船': '只剩 1 个方块时投掷 +450 分，每局一次',
}
# 英文客户端的名字 -> 上面用的名字
ENGLISH = {
    'Goldvein Square': '暗金方块', 'Turquoise Square': '翠蓝方块', 'Forest Square': '暗绿方块', 'Obsidian Square': '黑曜方块',
    'Gunmetal Square Ⅱ': '铸铁方块·二', 'Rose Salt Square Ⅱ': '瑰盐方块·二', 'Ebony Square': '乌木方块',
    'Cosmic Square': '深空方块', 'Indigo Square': '靛青方块', 'Lapis Square Ⅱ': '青金方块·二', 'Vermilion Square': '橙红方块',
    'Laurel Square': '桂冠方块', 'Emerald Square Ⅱ': '翡翠方块·二', 'Amethyst Square Ⅱ': '紫晶方块·二', 'Lead Square': '铅灰方块',
    'Plum Square': '深紫方块', 'Mint Square': '浅绿方块', 'Amber Square': '深黄方块', 'Limestone Square Ⅱ': '灰岩方块·二',
    'Sardonyx Square Ⅱ': '玛瑙方块·二', 'Startrace Square': '星痕方块', 'Smoky Square': '烟色方块', 'Pale Square': '苍白方块',
    'Old Alarm Clock': '旧闹钟', 'Miniature World': '微缩世界', 'Prism Shard': '棱镜碎片', 'Rainbow Candy': '虹色糖果',
    'Scarlet Key': '赤红钥匙', 'Insect Amber': '含虫琥珀', 'Model Mech': '机兵模型', 'Replica Sword': '仿制长剑',
    'Bubble Trap': '气泡陷阱', 'Crystal Matrix': '晶体阵列', 'Model Bike': '单车模型', "Fool's Sail": '愚人之船',
}
# 推荐时用不到的，名字原样保留；列在这里是为了把截断的名字还原成同一种写法
ENGLISH_ONLY = (
    'Magma Square', 'Gold Square', 'Opaline Square Ⅱ', 'Diamond Square Ⅱ', 'Topaz Square Ⅱ', 'Pebble Square Ⅱ',
    'Stasis Shell', 'Shimmer Star', 'Mother-of-Pearl', 'Canted Rift', 'Nether Lamp', 'Brass Key', 'Essence Crystal',
    'Portable Fuel', 'Irregular Rhythm', 'Inspiring Hand', 'Lucent Crystal', 'Unripened Explosive Charge', 'Compact Cookware',
    'Multi-Tool Knife', 'Nightmare Floatie', 'Audio Recorder', 'Mobile Phone', 'Portable Stereo', 'Pocket Camera',
    'Disciplined Mechascout', 'Oven Echo', 'Replica Astrite', 'Great Hunting Horn',
)
# 徽记改变计分规则时，优先和避开的物品
EMBLEM_ITEMS = {
    '聚响徽记': (('暗金方块', '黑曜方块', '铸铁方块·一', '铸铁方块·二', '乌木方块', '旧闹钟', '微缩世界'), ()),
    '共舞徽记': (('紫晶方块·二', '紫晶方块·一', '瑰盐方块·一', '瑰盐方块·二', '乌木方块', '单车模型', '微缩世界', '机兵模型'),
             ('暗金方块', '黑曜方块', '铸铁方块·一', '铸铁方块·二', '深空方块', '旧闹钟')),
}


def _preferences(text):
    """规则原文 -> (优先, 避开, 理由)。"""
    rules = parse_effect(text)
    if re.search(r'非.{0,8}方块会变为「?5点|other\s*than\s*1\s*or\s*5\s*change\s*to\s*5', text):
        return ('仿制长剑',), (), '每回合首掷必有一个方块变成 5'
    if rules.get('faces', (0,) * 6)[4] == 6:
        return ('机兵模型',), ('仿制长剑',), '掷出的 5 都变成 6'
    cost = rules.get('keep_cost', (0,) * 9)
    if cost[2] > cost[1]:
        return ('靛青方块',), ('乌木方块',), '保留偶数个会受伤'
    if 'turn_limit' in rules:
        return ('气泡陷阱',), (), '限定回合内必须取胜'
    return (), (), '没有影响配装的规则，用通用配装'


def _letters(text):
    """只留小写字母，免得空格和标点认错；“Ⅱ”写成 ii。有汉字的返回空。"""
    return '' if re.search('[一-龥]', text) else re.sub('[^a-z]', '', unicodedata.normalize('NFKC', text).lower())


_ENGLISH_KEYS = {_letters(english): name for english, name in (ENGLISH | {n: n for n in ENGLISH_ONLY}).items()}


def full_name(text):
    """游戏里长名字会显示成“瑰盐方块…”，还原成完整名字；英文名换成对应的中文名。"""
    text = text.rstrip('.…· ')
    if english := _letters(text):
        return next((name for key, name in _ENGLISH_KEYS.items() if key == english), None) or next(
            (name for key, name in _ENGLISH_KEYS.items() if len(english) >= 5 and key.startswith(english)), text)
    matches = [n for n in (*DICE, *CURIOS) if n == text or len(text) >= 4 and n.startswith(text)]
    return min(matches, key=lambda n: (n != text, n.endswith('·一')), default=text)     # 截断的先当二型，见 with_tier


def with_tier(name, special):
    """同一种方块的一型和二型名字都会被截断，只能靠品质分：一型是紫色，二型是蓝色。"""
    if special and name.endswith('·二'):
        return name[:-1] + '一'
    return name[:-1] + 'I' if special and name.endswith('Ⅱ') else name


def recommend(dice, curios=(), effect='', emblem='', slots=1):
    """dice 等为已解锁物品的名字（方块可重复），effect 为规则原文，返回建议的配装。"""
    prefer, avoid, reason = _preferences(effect)
    liked, disliked = EMBLEM_ITEMS.get(emblem, ((), ()))

    def ranked(owned, known):
        order = list(known)

        def key(name):
            base = order.index(name) if name in known else len(order) + (name == '苍白方块')
            return name not in prefer, name in avoid, name in disliked, name not in liked, base, name
        return sorted(map(full_name, owned), key=key)

    order = ranked([n for n in map(full_name, dice) if '方块' in n or 'Square' in n], DICE)      # 滤掉误识别出来的格子
    useless = {n for n in PAIRED if order.count(n) < 2}
    chosen, spare = [], []
    for name in order:
        full = name in LEGENDARY and any(n in LEGENDARY for n in chosen) or name in PAIRED and chosen.count(name) >= 2
        if not full:
            (spare if name in useless else chosen).append(name)
    return {'方块': (chosen + spare)[:6], '收藏品': list(dict.fromkeys(ranked(curios, CURIOS)))[:slots], '理由': reason}
