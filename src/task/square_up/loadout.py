"""配装推荐：按对手的规则和使用的徽记，从玩家已解锁的物品里挑。"""
import re

from src.task.square_up.effects import parse_effect

# 游戏内说明核对过的物品，按深岩徽记下的模拟得分从高到低；没列出的方块排在苍白方块之前
DICE = {
    '暗金方块': '投掷后复制另一个方块的点数，本回合连击后失效',
    '翠蓝方块': '1、3、5 点各 23.3%，其余各 10%',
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
PAIRED = {'黑曜方块', '紫晶方块·二'}                       # 凑齐两个才有用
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
# 徽记改变计分规则时，优先和避开的物品
EMBLEM_ITEMS = {
    '聚响徽记': (('暗金方块', '黑曜方块', '铸铁方块·二', '乌木方块', '旧闹钟', '微缩世界'), ()),
    '共舞徽记': (('紫晶方块·二', '瑰盐方块·二', '乌木方块', '单车模型', '微缩世界', '机兵模型'),
             ('暗金方块', '黑曜方块', '铸铁方块·二', '深空方块', '旧闹钟')),
}


def _preferences(text):
    """规则原文 -> (优先, 避开, 理由)。"""
    rules = parse_effect(text)
    if '变为「5点」' in text:
        return ('仿制长剑',), (), '每回合首掷必有一个方块变成 5'
    if rules.get('faces', (0,) * 6)[4] == 6:
        return ('机兵模型',), ('仿制长剑',), '掷出的 5 都变成 6'
    cost = rules.get('keep_cost', (0,) * 9)
    if cost[2] > cost[1]:
        return ('靛青方块',), ('乌木方块',), '保留偶数个会受伤'
    if 'turn_limit' in rules:
        return ('气泡陷阱',), (), '限定回合内必须取胜'
    return (), (), '没有影响配装的规则，用通用配装'


def full_name(text):
    """游戏里长名字会显示成“瑰盐方块…”，还原成完整名字。"""
    text = text.rstrip('.…·')
    return next((n for n in (*DICE, *CURIOS) if n == text or len(text) >= 4 and n.startswith(text)), text)


# 规则会影响配装的对手，原文取自游戏内的特殊效果说明；其他对手用通用配装
OPPONENT_RULES = {
    '艾莉盖特': '每回合第一次投掷方块时，1个非「1或5点」的方块会变为「5点」。',
    '马仪': '选取方块时若选取了偶数个方块，将受到444点「伤害」。',
    '威吉老妈': '投掷方块时，所有掷出的「5点」均会变为「6点」。',
    '文崔斯': '对局开始4个回合后，我方失败。',
}


def known_effect(opponent):
    """开打前就能知道的规则原文；没有特别要求的对手返回空。"""
    return OPPONENT_RULES.get(_plain(opponent), '')


def _plain(name):
    return re.sub(r'[^\w]', '', name)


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

    order = ranked([n for n in dice if '方块' in n], DICE)      # 滤掉误识别出来的格子
    useless = {n for n in PAIRED if order.count(n) < 2}
    chosen, spare = [], []
    for name in order:
        full = name in LEGENDARY and any(n in LEGENDARY for n in chosen) or name in PAIRED and chosen.count(name) >= 2
        if not full:
            (spare if name in useless else chosen).append(name)
    return {'方块': (chosen + spare)[:6], '收藏品': list(dict.fromkeys(ranked(curios, CURIOS)))[:slots], '理由': reason}
