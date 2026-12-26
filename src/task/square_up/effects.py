"""把游戏里的特殊效果原文解析成策略参数（Rules 的字段，外加 turn_limit 回合上限、
hit_cap 单次伤害占对手总血量的上限）。认不出的句子会被忽略。"""
import re

_NUMBERS = {'一': 1, '两': 2, '二': 2, '三': 3, '四': 4, '五': 5}


def _int(text):
    return _NUMBERS.get(text) or int(text)


def parse_effect(text):
    text = re.sub(r'[\s「」『』“”"]', '', text or '')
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
    if m := re.search(r'重投时，?有(\d+)%的?概率.{0,16}?减半', text):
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
    if re.search(r'触发过连击，?否则.{0,8}?无法被击败', text):
        rules['combo_to_kill'] = True
    if m := re.search(r'未能触发连击，?则结算时.{0,12}?降低(\d+)%', text):
        rules['no_combo_keep'] = 1 - int(m.group(1)) / 100
    if m := re.search(r'大于.{0,12}?(\d+)%时，?(?:只会|只|仅)', text):
        rules['hit_cap'] = int(m.group(1)) / 100
    if m := re.search(r'(\d+)个?回合后.{0,6}?我方失败', text):
        rules['turn_limit'] = int(m.group(1))
    if m := re.search(r'([1-6])点.{0,12}?(?:变为|变成|视为|转化为)([1-6])点', text):
        if not re.search(r'第一次|首次|非', text):
            a, b = int(m.group(1)), int(m.group(2))
            rules['faces'] = tuple(b if f == a else f for f in range(1, 7))
    return rules
