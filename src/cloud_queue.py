"""云鸣潮网页排队界面的纯文本识别与等待预算计算。

云游戏首页点「进入游戏」后可能进入网页排队（正在排队中 / 预计等待时间 /
< 90 分钟 / 退出排队）。以前只按固定的登录超时时间等待，队列长于超时就
误报失败，也看不到当前预计还要等多久。

这里只做纯文本解析（不依赖 OCR 或 Qt）：由 ``BaseWWTask.wait_login`` 把
OCR 文本传进来，得到是否处于排队界面、预计等待秒数和前方排队人数，并据此
计算带缓冲的等待预算。
"""

from __future__ import annotations

import re
from dataclasses import dataclass


_QUEUE_MARKER_RE = re.compile(
    r'正\s*在\s*排\s*[队隊]|排\s*[队隊]\s*中|高\s*速\s*排\s*[队隊]|正\s*在\s*等\s*候|等\s*候\s*排\s*[队隊]|'
    r'Waiting\s+in\s+(?:the\s+)?queue|In\s+queue|Queued|'
    r'Position\s+in\s+queue|前\s*方(?:还有|有)?\s*\d+\s*(?:人|位)',
    re.IGNORECASE,
)
_WAIT_LABEL_RE = re.compile(
    r'预\s*计\s*等\s*待(?:\s*时\s*间)?|預計\s*等待(?:\s*時間)?|'
    r'Estimated\s+wait(?:\s+time)?|Wait(?:ing)?\s+time',
    re.IGNORECASE,
)
_PEOPLE_AHEAD_RE = re.compile(
    r'(?:前方(?:还有|有)?|前面(?:还有|有)?|排队人数|排隊人數|Position\s+in\s+queue|'
    r'People\s+ahead|Users?\s+ahead)[^\d]{0,8}(\d+)\s*(?:人|位|users?|people)?',
    re.IGNORECASE,
)
# 例：5 分钟 / < 90 分钟 / < 10 秒 / 1 小时 20 分钟 / 25min / 90 minutes
_DURATION_RE = re.compile(
    r'(\d+(?:\.\d+)?)\s*'
    r'(小时|小時|hours?|hrs?|h|分钟|分鐘|minutes?|mins?|min|秒钟|秒鐘|seconds?|secs?|sec|分|秒|s)'
    r'(?![a-z])',
    re.IGNORECASE,
)


@dataclass(frozen=True)
class CloudQueueState:
    active: bool = False
    wait_seconds: int | None = None
    people_ahead: int | None = None

    @property
    def wait_text(self) -> str:
        return format_wait(self.wait_seconds)


def _normalize(text: str) -> str:
    text = str(text or '').replace('\u3000', ' ')
    # OCR 常把半角符号识别成全角，统一后再匹配。
    return text.replace('＜', '<').replace('：', ':').replace('　', ' ')


def _unit_seconds(unit: str) -> int:
    unit = unit.strip().lower()
    if unit in ('秒', '秒钟', '秒鐘') or unit.startswith('sec') or unit == 's':
        return 1
    if unit in ('分', '分钟', '分鐘') or unit.startswith('min'):
        return 60
    return 3600


def _duration_seconds(text: str) -> int | None:
    """从一段文字中解析时长；支持 "1 小时 20 分钟" 这类多段累加。"""
    if not text:
        return None
    matches = list(_DURATION_RE.finditer(text))
    if not matches:
        return None
    total = 0.0
    # 只累加彼此相邻的时长片段，避免把一段里无关的数字拼起来。
    last_end = None
    for match in matches:
        if last_end is not None:
            between = text[last_end:match.start()]
            if len(between.strip(' ，,;；/')) > 4:
                break
        total += float(match.group(1)) * _unit_seconds(match.group(2))
        last_end = match.end()
    seconds = int(round(total))
    return seconds if seconds > 0 else None


def parse_cloud_queue_texts(texts) -> CloudQueueState:
    """把一帧的 OCR 文本解析成排队状态。

    ``texts`` 可以是字符串列表或带 ``.name`` 的 OCR 识别框列表；没有排队
    特征时返回 ``active=False``。
    """
    parts = []
    for item in texts or []:
        value = getattr(item, 'name', item)
        value = _normalize(value).strip()
        if value:
            parts.append(value)
    if not parts:
        return CloudQueueState()

    joined = '\n'.join(parts)
    active = bool(_QUEUE_MARKER_RE.search(joined) or _WAIT_LABEL_RE.search(joined))
    if not active:
        return CloudQueueState()

    wait_seconds = None
    label = _WAIT_LABEL_RE.search(joined)
    if label:
        # 标签后紧邻的文本优先，避免同屏其它带时间单位的文字干扰。
        wait_seconds = _duration_seconds(joined[label.end():label.end() + 80])
    if wait_seconds is None:
        wait_seconds = _duration_seconds(joined)

    people_ahead = None
    people = _PEOPLE_AHEAD_RE.search(joined)
    if people:
        try:
            people_ahead = int(people.group(1))
        except (TypeError, ValueError):
            people_ahead = None

    return CloudQueueState(active=True, wait_seconds=wait_seconds, people_ahead=people_ahead)


def format_wait(seconds: int | float | None) -> str:
    """把秒数转成简短中文，未知时返回「等待时间识别中」。"""
    if seconds is None:
        return '等待时间识别中'
    seconds = max(0, int(round(float(seconds))))
    if seconds < 60:
        return f'{seconds} 秒'
    minutes, rest = divmod(seconds, 60)
    if minutes < 60:
        if rest:
            return f'{minutes} 分 {rest} 秒'
        return f'{minutes} 分钟'
    hours, minutes = divmod(minutes, 60)
    if minutes:
        return f'{hours} 小时 {minutes} 分钟'
    return f'{hours} 小时'


def format_waiting_message(wait_seconds: int | float | None,
                           people_ahead: int | None = None) -> str:
    """排队时显示在日志/当前任务里的提示，例如「正在等待云游戏进入，预计还有 18 分钟」。"""
    if wait_seconds is None:
        message = '正在等待云游戏进入，排队时间识别中…'
    else:
        message = f'正在等待云游戏进入，预计还有 {format_wait(wait_seconds)}'
    if people_ahead is not None:
        message += f'（前方 {people_ahead} 人）'
    return message


def queue_timeout_seconds(wait_seconds: int | float | None, *, default_timeout: float,
                          max_wait: float = 4 * 3600) -> float:
    """按预计等待时间给等待预算：预计时间 + 缓冲，不短于原超时，并设总上限。

    没识别出预计时间时返回原超时；排队时间很长（如 < 90 分钟）时按排队时间
    放宽，而不是固定 600 秒一到就判超时。
    """
    if wait_seconds is None:
        return float(default_timeout)
    wait = max(0.0, float(wait_seconds))
    buffer = max(120.0, min(900.0, wait * 0.2))
    return min(max(float(default_timeout), wait + buffer), float(max_wait))
