import re

from src.task.quest_stars import quest_stars


FOLLOW_OBJECTIVE_RE = re.compile(
    r'跟随|跟隨|跟着|跟著|护送|護送|(?:和|与|與|同).{1,20}?(?:一起|一同|同行)'
    r'|\b(?:follow|escort|accompany)\b|\b(?:go|head|walk|travel|proceed|move)\b.{0,60}\bwith\b'
    r'|と一緒に|とともに|について行|を追いかけ|を護衛|와 함께|과 함께|따라가|호위'
    r'|\b(?:sigue a|acompaña a|escolta a|(?:ve|dirígete|viaja) .{0,55}con )',
    re.I,
)


def follow_marker(frame):
    matches = quest_stars(frame)
    return matches[0] if len(matches) == 1 else None
