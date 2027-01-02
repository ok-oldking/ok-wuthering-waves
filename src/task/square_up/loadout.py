"""Loadout advice: choose from the unlocked items according to the opponent's rule and the emblem."""
import re
import unicodedata
from difflib import SequenceMatcher

from src.task.square_up.effects import parse_effect
from src.task.square_up.texts import simplify

# Effects checked in game, from the highest simulated score with Emblem of Bedrock to the lowest; unlisted dice rank just
# above Pale Square
DICE = {
    '暗金方块': 'Copies the value of another die; inactive after a Combo this turn',
    '瑰盐方块·一': '+75 points in a straight or as a single die',
    '翡翠方块·一': '+50 points when kept on a 1 or 5',
    '翠蓝方块': '1, 3 and 5 at 23.3% each, the others at 10%',
    '青金方块·一': '+10x its value in points',
    '铸铁方块·一': '+75 points in pairs, three pairs or three and more of a kind',
    '暗绿方块': '1 and 5 at 22.5% each, the others at 13.8%',
    '黑曜方块': 'With two equipped, 50% chance to roll the same value',
    '铸铁方块·二': '+50 points in pairs, three pairs or three and more of a kind',
    '瑰盐方块·二': '+50 points in a straight or as a single die',
    '乌木方块': '+10% base points when keeping an even number of dice',
    '深空方块': '+100 points in a hand without 1 or 5',
    '靛青方块': '+10% base points when keeping an odd number of dice',
    '青金方块·二': '+6x its value in points',
    '橙红方块': 'A reroll always gives a different value',
    '桂冠方块': '+100 points when kept on a 2, 3, 4 or 6',
    '翡翠方块·二': '+50 points when kept on a 5',
    '紫晶方块·二': 'With two equipped, they always roll different values',
    '紫晶方块·一': 'With two equipped, 50% chance to roll adjacent values',
    '铅灰方块': 'Restores 100 HP when only pairs, three pairs or three and more of a kind are kept',
    '深紫方块': 'Restores 100 HP when all dice kept have different values',
    '浅绿方块': '2, 4 and 6 at 23.3% each, the others at 10%',
    '深黄方块': 'A reroll always gives the same value, once per turn',
    '灰岩方块·二': '+1 Heat Energy when kept (for Emblem of Flare)',
    '玛瑙方块·二': 'Deals 20x its value when kept in Blazing State (for Emblem of Flare)',
    '星痕方块': 'A 1 can count as any value, once per turn; not used by the strategy yet',
    '烟色方块': 'With two equipped, their sum is always 7; worse than plain dice in simulations',
}
LEGENDARY = {'暗金方块', '桂冠方块', '星痕方块', '熔浆方块', '纯金方块'}          # Only one can be equipped
PAIRED = {'黑曜方块', '紫晶方块·二', '紫晶方块·一'}                       # Only useful as a pair
CURIOS = {
    '旧闹钟': '+10% base points for pairs, three pairs and three and more of a kind',
    '微缩世界': '+5% to all points',
    '棱镜碎片': '+120 points when banking if only odd values were kept this turn',
    '虹色糖果': '+30 points for each roll',
    '赤红钥匙': '+100 points for keeping at most two dice, once per turn',
    '含虫琥珀': '+150 points when banking with exactly three dice left',
    '机兵模型': '+25 base points for a single 1',
    '仿制长剑': '+25 base points for a single 5',
    '气泡陷阱': '+10% to all points in the first two turns',
    '晶体阵列': '+200 points when banking if only even values were kept this turn',
    '单车模型': '+10% base points for straights',
    '愚人之船': '+450 points for rolling with one die left, once per match',
}
# Name in the English client -> name used above
ENGLISH = {
    'Goldvein Square': '暗金方块', 'Turquoise Square': '翠蓝方块', 'Forest Square': '暗绿方块', 'Obsidian Square': '黑曜方块',
    'Gunmetal Square Ⅱ': '铸铁方块·二', 'Rose Salt Square Ⅱ': '瑰盐方块·二', 'Ebony Square': '乌木方块',
    'Cosmic Square': '深空方块', 'Indigo Square': '靛青方块', 'Lapis Square Ⅱ': '青金方块·二', 'Vermilion Square': '橙红方块',
    'Laurel Square': '桂冠方块', 'Emerald Square Ⅱ': '翡翠方块·二', 'Amethyst Square Ⅱ': '紫晶方块·二', 'Lead Square': '铅灰方块',
    'Plum Square': '深紫方块', 'Mint Square': '浅绿方块', 'Amber Square': '深黄方块', 'Limestone Square Ⅱ': '灰岩方块·二',
    'Sardonyx Square Ⅱ': '玛瑙方块·二', 'Startrace Square': '星痕方块', 'Smoky Square': '烟色方块', 'Pale Square': '苍白方块',
    'Magma Square': '熔浆方块', 'Gold Square': '纯金方块',
    'Old Alarm Clock': '旧闹钟', 'Miniature World': '微缩世界', 'Prism Shard': '棱镜碎片', 'Rainbow Candy': '虹色糖果',
    'Scarlet Key': '赤红钥匙', 'Insect Amber': '含虫琥珀', 'Model Mech': '机兵模型', 'Replica Sword': '仿制长剑',
    'Bubble Trap': '气泡陷阱', 'Crystal Matrix': '晶体阵列', 'Model Bike': '单车模型', "Fool's Sail": '愚人之船',
}
# Not used by the advice, so names are kept as they are; listed only to restore names that were cut off
ENGLISH_ONLY = (
    'Opaline Square Ⅱ', 'Diamond Square Ⅱ', 'Topaz Square Ⅱ', 'Pebble Square Ⅱ',
    'Stasis Shell', 'Shimmer Star', 'Mother-of-Pearl', 'Canted Rift', 'Nether Lamp', 'Brass Key', 'Essence Crystal',
    'Portable Fuel', 'Irregular Rhythm', 'Inspiring Hand', 'Lucent Crystal', 'Unripened Explosive Charge', 'Compact Cookware',
    'Multi-Tool Knife', 'Nightmare Floatie', 'Audio Recorder', 'Mobile Phone', 'Portable Stereo', 'Pocket Camera',
    'Disciplined Mechascout', 'Oven Echo', 'Replica Astrite', 'Great Hunting Horn',
)
# Items to prefer and to avoid with emblems that change the scoring rules
EMBLEM_ITEMS = {
    '聚响徽记': (('暗金方块', '黑曜方块', '铸铁方块·一', '铸铁方块·二', '乌木方块', '旧闹钟', '微缩世界'), ()),
    '共舞徽记': (('紫晶方块·二', '紫晶方块·一', '瑰盐方块·一', '瑰盐方块·二', '乌木方块', '单车模型', '微缩世界', '机兵模型'),
             ('暗金方块', '黑曜方块', '铸铁方块·一', '铸铁方块·二', '深空方块', '旧闹钟')),
}


def _preferences(text):
    """Special effect -> (preferred items, items to avoid)."""
    text = simplify(text or '')
    rules = parse_effect(text)
    if re.search(r'非.{0,8}方块会变为「?5点|other\s*than\s*1\s*or\s*5\s*change\s*to\s*5', text):
        return ('仿制长剑',), ()                  # the first roll of each turn always has a 5
    if rules.get('faces', (0,) * 6)[4] == 6:
        return ('机兵模型',), ('仿制长剑',)        # there are no 5s
    cost = rules.get('keep_cost', (0,) * 9)
    if cost[2] > cost[1]:
        return ('靛青方块',), ('乌木方块',)        # keeping an even number of dice hurts
    if 'turn_limit' in rules:
        return ('气泡陷阱',), ()                  # only a few turns to win
    return (), ()


def _letters(text):
    """Keep lower case letters only, as spaces and punctuation are often misread; "Ⅱ" becomes "ii". Empty for Chinese text."""
    return '' if re.search('[一-龥]', text) else re.sub('[^a-z]', '', unicodedata.normalize('NFKC', text).lower())


_ENGLISH_KEYS = {_letters(english): name for english, name in (ENGLISH | {n: n for n in ENGLISH_ONLY}).items()}


def full_name(text):
    """Restore a name that was cut off, such as "瑰盐方块…"; English names become the Chinese ones used here."""
    text = simplify(text.rstrip('.…· '))
    if english := _letters(text):
        if exact := _ENGLISH_KEYS.get(english):
            return exact
        if len(english) < 5:
            return text
        if cut := next((name for key, name in _ENGLISH_KEYS.items() if key.startswith(english)), None):
            return cut
        # A letter may be misread, such as "Amethvst"; only accept a match that is clearly better than any other
        close = sorted(((SequenceMatcher(None, english, key[:len(english)]).ratio(), name) for key, name in _ENGLISH_KEYS.items()),
                       reverse=True)
        return close[0][1] if close[0][0] >= .8 and close[0][0] - close[1][0] >= .1 else text
    matches = [n for n in (*DICE, *CURIOS) if n == text or len(text) >= 4 and n.startswith(text)]
    # A name that was cut off counts as tier II for now, see with_tier
    return min(matches, key=lambda n: (n != text, n.endswith('·一')), default=text)


def english_name(name):
    """The English client's name of an item; names without one are returned unchanged."""
    if name.endswith('·一'):
        return english_name(name[:-1] + '二')[:-1] + 'I'
    return next((english for english, chinese in ENGLISH.items() if chinese == name), name)


def with_tier(name, special):
    """Tier I and II names are cut off the same way, so tell them apart by rarity: tier I is purple, tier II is blue."""
    if special and name.endswith('·二'):
        return name[:-1] + '一'
    return name[:-1] + 'I' if special and name.endswith('Ⅱ') else name


def recommend(dice, curios=(), effect='', emblem='', slots=1):
    """dice and curios are the names of unlocked items (dice may repeat), effect is the special effect. Returns the
    suggested loadout."""
    prefer, avoid = _preferences(effect)
    liked, disliked = EMBLEM_ITEMS.get(emblem, ((), ()))

    def ranked(owned, known):
        order = list(known)

        def key(name):
            base = order.index(name) if name in known else len(order) + (name == '苍白方块')
            return name not in prefer, name in avoid, name in disliked, name not in liked, base, name
        return sorted(map(full_name, owned), key=key)

    order = ranked([n for n in map(full_name, dice) if '方块' in n or 'Square' in n], DICE)      # Drop cells that were misread
    useless = {n for n in PAIRED if order.count(n) < 2}
    chosen, spare = [], []
    for name in order:
        full = name in LEGENDARY and any(n in LEGENDARY for n in chosen) or name in PAIRED and chosen.count(name) >= 2
        if not full:
            (spare if name in useless else chosen).append(name)
    return {'dice': (chosen + spare)[:6], 'curios': list(dict.fromkeys(ranked(curios, CURIOS)))[:slots]}
