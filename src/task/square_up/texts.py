"""游戏画面上的文字：代码里按简体中文的写法查找，这里补上英文客户端对应的写法（正则）。"""
ENGLISH = {
    # 挑战详情页
    '挑战详情': 'Details$',
    '装备调整': 'Edit Build',
    '^开始挑战$': '^Start Challenge$',
    '槽位|开始挑战': '(?i:slot|challenge)',
    '^确定$': '^Confirm$',
    # 配装
    '选择残象徽记': r'TD\s*Emblem',
    '当前使用': '^Active$',
    '空白方案': r'Empty\s*Build',
    '新建方案': r'New\s*Build',
    '使用方案': r'Use\s*Build',
    '编辑': '^Edit$',
    '完成调整': '^Confirm$',
    '完成调整|预设方案': 'Confirm|Presets',
    '^下一步$': '^Next$',
    r'等级.?(\d)': r'(?:Lv|Level)\D{0,3}(\d)',
    # 对局
    '^投掷$': '(?i:^ro[l1i|]{0,2}$)',
    '查看方块': r'View\s*Squares?',
    '需要计分': r'want\s*to\s*score',
    '得分统计': r'Scoring\s*Stats',
    '^再次挑战$': r'(?i:^(?:Challenge\s*Again|Retry|Rematch|Try\s*Again)$)',
    '获胜奖励': r'Victory\s*Rewards',
    '下一个对手': r'Next\s*Opponent',
    '特殊效果': r'(?i:(?:Environment|Special)\s*Effect)',
    '继续': '(?i:continue)',
    '最后一页': r'(?i:last\s*page)',
    '^确?认$': '^Confirm$',
    '无视我方装备的.{0,2}残象徽记': r'ignores\s*the\s*effects\s*of\s*your\s*equipped',
    # 大世界
    '挑战': r'Challenge|^Start$',
}


def both(pattern):
    """同时匹配两种语言的正则；没有登记英文的（如数字）保持原样。"""
    return f'{pattern}|{ENGLISH[pattern]}' if pattern in ENGLISH else pattern
