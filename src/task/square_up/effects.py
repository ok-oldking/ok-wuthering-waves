"""Parse special effects, in Simplified Chinese or English, into strategy parameters: the fields of Rules, plus
turn_limit (turns before losing), hit_cap (largest hit as a share of the opponent's max HP) and single_boost
(score factors for single dice and for other hands) and lose_below (share of our max HP that loses the match).
Unknown sentences are ignored."""
import re

from src.task.square_up.texts import simplify

_NUMBERS = {'一': 1, '两': 2, '二': 2, '三': 3, '四': 4, '五': 5}


def _int(text):
    return _NUMBERS.get(text) or int(text)


def parse_effect(text):
    text = simplify(re.sub(r'[\s「」『』“”"]', '', text or ''))
    chinese = len(re.findall('[一-龥]', text))        # A dash may be misread as a Chinese character, so go by the majority
    return _parse_chinese(text) if chinese > len(re.findall('[A-Za-z]', text)) else _parse_english(text.lower())


def _parse_english(text):
    """English text in lower case, without spaces."""
    rules, cost = {}, [0] * 9

    def number(pattern):
        found = re.search(pattern, text)
        return int(next(filter(None, found.groups()))) if found else None

    # The wording in game differs from what guides quote, so accept several forms of each rule
    # Rewrite "Take 444 damage when keeping ..." as "keeping ... deals 444 damage", so that each rule is written once
    swapped = re.sub(r'takes?(\d+)(?:extra)?damage(?:when(?:ever)?|foreach|forevery|every|eachtime)(?:theplayer|aplayer|you)?([^.;:]*)', r'\2deals\1damage', text)
    if m := re.search(r'bust(?:ed)?,?(?:they|you|theplayer)?(?:causesyouto)?(?:takes?|deals)(\d+)(?:extra)?damage', swapped):
        rules['bust_cost'] = int(m.group(1))
    if m := re.search(r'an(even|odd)numberofsquares[^.]{0,20}?deals(\d+)damage', swapped):
        cost = [int(m.group(2)) if n and (n % 2 == 0) == (m.group(1) == 'even') else 0 for n in range(9)]
    elif m := re.search(r'exactly([1-6])squares?[^.]{0,20}?deals(\d+)damage', swapped):
        cost[int(m.group(1))] = int(m.group(2))
    elif m := re.search(r'(?:aftereachkeep|eachtime(?:theplayer|aplayer|you)keeps?(?:squares)?),?(?:theplayer|they|you)?takes?(\d+)damage'
                        r'|takes?(\d+)damageaftereachkeep|^keep(?:s|ing)?(?:squares)?deals(\d+)damage', swapped):
        cost = [0] + [int(next(filter(None, m.groups())))] * 8
    if any(cost):
        rules['keep_cost'] = tuple(cost)
    if m := re.search(r'(?:squares?(?:rolled)?showing(?:an?)?1|1rolled|rolled1|rollinga1)[^.]{0,30}?deals(\d+)damage', swapped):
        rules['one_cost'] = int(m.group(1))
    if (taken := number(r'takes?(\d+)damagewhenkeepinga?(?:four|pair|three|trips|quads)')) is not None:
        rules['group_cost'] = taken
    if (percent := number(r'reroll.{0,30}?(\d+)%chance.{0,60}?hal(?:ved|f|ves)')) is not None:
        rules['reroll_tax'] = percent / 200
    if (floor := number(r'(?:fewerthan|lessthan|lowerthan|below)(\d+)(?:points)?.{0,60}?clear')) is not None:
        rules['end_floor'] = floor
    if m := re.search(r'(?:fewerthan|lessthan|lowerthan|below)(\d+)(?:points)?,?.{0,30}?gains?(\d+)extrapoints', text):
        rules['end_bonus'] = int(m.group(1)), int(m.group(2))
    if (most := number(r"(?:nomorethan|keepupto|atmost|(?:(?:can|may|must)not|can't|cant)(?:be)?(?:keep|kept|keeping)?morethan)([1-6])squares?")) is not None:
        rules['max_keep'] = most
    elif (above := number(r'keepmorethan([1-5])square')) is not None:
        rules['min_keep'] = above + 1
    if re.search(r'combo.{0,80}?cannotbedefeated|cannotbedefeated.{0,80}?combo', text):
        rules['combo_to_kill'] = True
    if (percent := number(r'(?:nottrigger|nottriggered|without(?:triggering)?)acombo.{0,80}?by(\d+)%')) is not None:
        rules['no_combo_keep'] = 1 - percent / 100
    if (percent := number(r'(?:exceeds|morethan|over)(\d+)%of.{0,40}?maxhp.{0,60}?only')) is not None:
        rules['hit_cap'] = percent / 100
    if (turns := number(r'(?:lose|lost|fail|defeated)[^.]{0,20}?after(\d+)turns|(?<=after)(\d+)turns[^.]{0,20}?(?:lose|lost|fail)')) is not None:
        rules['turn_limit'] = turns
    if m := re.search(r'singlesquares?by(\d+)%.{0,60}?(?:reduce|decrease|lower).{0,60}?by(\d+)%', text):
        rules['single_boost'] = 1 + int(m.group(1)) / 100, 1 - int(m.group(2)) / 100
    if (percent := number(r'yourhp(?:falls|drops|is)?(?:below|lowerthan|lessthan)(\d+)%.{0,20}?lose')) is not None:
        rules['lose_below'] = percent / 100
    if m := re.search(r'every([1-6])rolledbecomesa([1-6])', text):
        a, b = int(m.group(1)), int(m.group(2))
        rules['faces'] = tuple(b if f == a else f for f in range(1, 7))
    return rules


def _parse_chinese(text):
    rules, cost = {}, [0] * 9
    count = r'([1-6一两二三四五])[个枚]'

    if m := re.search(r'空掷.{0,16}?(\d{2,4})点?伤害', text):
        rules['bust_cost'] = int(m.group(1))
    if m := re.search(r'(偶|奇)数个.{0,20}?(\d{2,4})点?伤害', text):
        cost = [int(m.group(2)) if n and (n % 2 == 0) == (m.group(1) == '偶') else 0 for n in range(9)]
    elif m := re.search(r'[仅只]?选取(?:了|的)?[仅只]?(?:方块数量?为)?' + count + r'方块时?.{0,12}?(\d{2,4})点?伤害', text):
        cost[_int(m.group(1))] = int(m.group(2))
    if m := re.search(r'每投?掷?出1个1点，?(?:将|自身)?受到(\d{2,4})点?伤害', text):
        rules['one_cost'] = int(m.group(1))
    if m := re.search(r'每次(?:完成)?选取(?:方块)?时，?自身受到(\d{2,4})点?伤害', text):
        cost = [0] + [int(m.group(1))] * 8
    if any(cost):
        rules['keep_cost'] = tuple(cost)
    if m := re.search(r'选取[^。；]{0,16}?同点[^。；]{0,12}?受到(\d{2,4})点?伤害', text):
        rules['group_cost'] = int(m.group(1))
    if m := re.search(r'重投时，?有(\d+)%的?[概机]率.{0,16}?减半', text):
        rules['reroll_tax'] = int(m.group(1)) / 200
    if m := re.search(r'分数(?:小于|低于|不足)(\d{2,4}).{0,20}?清空', text):
        rules['end_floor'] = int(m.group(1))
    elif m := re.search(r'分数(?:小于|低于|不足)(\d{2,4}).{0,20}?(?:额外)?(?:获得|增加)(\d{2,4})', text):
        rules['end_bonus'] = int(m.group(1)), int(m.group(2))
    if m := re.search(r'(?:最多.{0,8}?|(?:不能|无法|不可|不得)(?:选取)?(?:多于|超过))' + count, text):
        rules['max_keep'] = _int(m.group(1))
    if m := re.search(r'(?:至少|不少于)(?:需要?)?(?:选取)?' + count, text):
        rules['min_keep'] = _int(m.group(1))
    elif re.search(r'选取方块的?数量必须(?:多于|超过|大于)[1一]|(?:多于|超过|大于)[1一][个枚].{0,20}?否则.{0,8}?空掷|[仅只]选取.{0,3}[1一][个枚].{0,16}?空掷', text):
        rules['min_keep'] = 2
    if re.search(r'触发过[连联]击，?否则.{0,8}?无法被击败', text):
        rules['combo_to_kill'] = True
    if m := re.search(r'未能触发[连联]击，?则结算时.{0,12}?降低(\d+)%', text):
        rules['no_combo_keep'] = 1 - int(m.group(1)) / 100
    if m := re.search(r'大于.{0,12}?(\d+)%时，?(?:只会|只|仅)', text):
        rules['hit_cap'] = int(m.group(1)) / 100
    if m := re.search(r'方块.{0,6}?基础分数提高(\d+)%，?其他分数组合.{0,10}?降低(\d+)%', text):
        rules['single_boost'] = 1 + int(m.group(1)) / 100, 1 - int(m.group(2)) / 100
    if m := re.search(r'我方生命值低于(\d+)%时，?.{0,6}?失败', text):
        rules['lose_below'] = int(m.group(1)) / 100
    if m := re.search(r'(\d+)个?回合后.{0,6}?我方失败', text):
        rules['turn_limit'] = int(m.group(1))
    if m := re.search(r'([1-6])点.{0,12}?(?:变为|变成|视为|转化为)([1-6])点', text):
        if not re.search(r'第一次|首次|非', text):
            a, b = int(m.group(1)), int(m.group(2))
            rules['faces'] = tuple(b if f == a else f for f in range(1, 7))
    return rules
