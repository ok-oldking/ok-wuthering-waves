"""Read the dice to choose from: find the diamond-shaped label below each die, then match its digit against templates."""
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

WIDTH, HEIGHT = 2560, 1440
LABEL_Y = 782            # Height of the label centres
DIE_Y = 670              # Height at which to click the dice
STRIP = 44               # Half height of the strip around the labels
DIGIT_W, DIGIT_H = 26, 42
MIN_MATCH = .75
_digits = None


@dataclass(frozen=True)
class Die:
    value: int
    x: float             # Relative position, ready for click
    y: float
    selected: bool
    confidence: float
    scoring: bool = False    # Selected, and the current selection scores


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
    # Allow an offset of a few pixels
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
    """Return all dice from left to right, or an empty list if any of them is unclear, so that the next frame is tried."""
    strip = label_strip(frame)
    if strip is None:
        return []
    dark = (strip.max(axis=2) < 28).astype(np.uint8)
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    # Remove thin shadows attached to the diamonds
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
        # Off-white when not selected; when selected, teal, or red if the selection does not score yet
        colour = border.mean(axis=0)
        selected = bool(colour.max() - colour.min() > 40)
        scoring = selected and bool(colour[1] > colour[2])
        dice.append(Die(value, x / WIDTH, DIE_Y / HEIGHT, selected, confidence, scoring))
    return dice if len(dice) <= 8 else []


BALL_X, BALL_Y, BALL_R = 262, 1187, 27     # The orb in Emblem of Elixir


def read_elixir(frame):
    """The number of stars in the orb of Emblem of Elixir is the Elixir Number of this turn; 0 if undecided or unclear."""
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
