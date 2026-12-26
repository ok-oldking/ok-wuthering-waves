"""从游戏画面读取待选方块：定位每个方块下方的菱形数字牌，再用模板识别数字。"""
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

WIDTH, HEIGHT = 2560, 1440
LABEL_Y = 782            # 数字牌中心高度
DIE_Y = 670              # 点击方块的高度
STRIP = 44               # 数字牌上下取的范围
DIGIT_W, DIGIT_H = 26, 42
MIN_MATCH = .75
_digits = None


@dataclass(frozen=True)
class Die:
    value: int
    x: float             # 相对坐标，可直接交给 click
    y: float
    selected: bool
    confidence: float
    scoring: bool = False    # 已选中，且目前选中的组合能得分


def _ring():
    yy, xx = np.mgrid[-STRIP:STRIP, -STRIP:STRIP]
    distance = abs(yy) + abs(xx)
    return (distance >= 33) & (distance <= 40), distance <= 28


RING, INSIDE = _ring()


def _digit(strip, x):
    y = STRIP
    crop = strip[y - DIGIT_H // 2:y + DIGIT_H // 2, x - DIGIT_W // 2:x + DIGIT_W // 2]
    return crop.max(axis=2).astype(np.float32)


def _templates():
    global _digits
    if _digits is None:
        data = np.fromfile(Path(__file__).with_name('digits.png'), np.uint8)
        sheet = cv2.imdecode(data, cv2.IMREAD_GRAYSCALE).astype(np.float32)
        _digits = [sheet[:, i * DIGIT_W:(i + 1) * DIGIT_W] for i in range(6)]
    return _digits


def _classify(crop):
    # 允许几个像素的偏移
    padded = cv2.copyMakeBorder(crop, 4, 4, 4, 4, cv2.BORDER_CONSTANT)
    scores = [float(cv2.matchTemplate(padded, t, cv2.TM_CCOEFF_NORMED).max()) for t in _templates()]
    best = int(np.argmax(scores))
    return best + 1, scores[best]


def label_strip(frame):
    if frame is None or abs(frame.shape[1] / frame.shape[0] - 16 / 9) > .012:
        return None
    if frame.shape[:2] != (HEIGHT, WIDTH):
        frame = cv2.resize(frame[:, :, :3], (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
    return frame[LABEL_Y - STRIP:LABEL_Y + STRIP, :, :3]


def read_dice(frame):
    """从左到右返回所有方块；有任何一个认不准就返回空列表，等下一帧。"""
    strip = label_strip(frame)
    if strip is None:
        return []
    dark = (strip.max(axis=2) < 28).astype(np.uint8)
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    # 腐蚀掉与菱形相连的细阴影
    core = cv2.erode(dark, np.ones((15, 15), np.uint8))
    _, _, stats, centers = cv2.connectedComponentsWithStats(core)
    dice = []
    for i in np.argsort(centers[:, 0]):
        x, y = centers[i]
        if i == 0 or not .3 * WIDTH < x < .7 * WIDTH or abs(y - STRIP) > 8:
            continue
        x = round(x)
        patch = strip[:, x - STRIP:x + STRIP].astype(int)
        border = patch[RING]
        border = border[border.max(axis=1) > 150]
        if len(border) < 350 or np.median(patch[INSIDE].max(axis=1)) > 40:
            continue
        value, confidence = _classify(_digit(strip, x))
        if confidence < MIN_MATCH:
            return []
        # 未选中是灰白色；选中是青绿色，若目前的组合还不能得分则是红色
        colour = border.mean(axis=0)
        selected = bool(colour.max() - colour.min() > 40)
        scoring = selected and bool(colour[1] > colour[2])
        dice.append(Die(value, x / WIDTH, DIE_Y / HEIGHT, selected, confidence, scoring))
    return dice if len(dice) <= 8 else []


BALL_X, BALL_Y, BALL_R = 262, 1187, 27     # 灵药徽记中间的圆球


def read_elixir(frame):
    """灵药徽记圆球里的星星数就是本回合的灵药点数；还没决定或看不清时返回 0。"""
    if label_strip(frame) is None:
        return 0
    if frame.shape[:2] != (HEIGHT, WIDTH):
        frame = cv2.resize(frame[:, :, :3], (WIDTH, HEIGHT), interpolation=cv2.INTER_AREA)
    ball = frame[BALL_Y - BALL_R:BALL_Y + BALL_R, BALL_X - BALL_R:BALL_X + BALL_R, :3]
    yy, xx = np.mgrid[-BALL_R:BALL_R, -BALL_R:BALL_R]
    stars = ((ball.min(axis=2) > 165) & (yy ** 2 + xx ** 2 < (BALL_R - 5) ** 2)).astype(np.uint8)
    _, _, stats, _ = cv2.connectedComponentsWithStats(stars, connectivity=4)
    count = sum(12 <= int(area) <= 120 for area in stats[1:, cv2.CC_STAT_AREA])
    return int(count) if count in (2, 3, 4, 6) else 0
