"""Locate an F2 guidebook row by its number, without knowing where the section headers are.

Scroll in overlapping steps, measure how far the list really moved by matching the
last visible rows in the next frame, and count rows by their absolute position.
Any step that cannot be verified returns None, so a wrong row is never clicked.
"""
import cv2
import numpy as np

from ok import Logger
from src.task.boss_picker import BossRows, center, guide_scale, normal

logger = Logger.get_logger(__name__)

WEEKLY_TOP = 272  # The weekly tab has an extra line with the remaining claims.
VIEW_BOTTOM = 930
ANCHOR_HEIGHT = 160  # Taller than one row, so it always contains a portrait or title.


def _list_strip(image):
    return image[:VIEW_BOTTOM, 750:image.shape[1] - 615]


def scrolled_distance(before, after, top):
    """Pixels (1080p) the list moved up between two frames, or None if unclear."""
    before, after = _list_strip(before), _list_strip(after)
    if before.shape != after.shape:
        return None
    anchor_y = VIEW_BOTTOM - ANCHOR_HEIGHT
    scores = cv2.matchTemplate(after[top:], before[anchor_y:], cv2.TM_CCOEFF_NORMED)[:, 0]
    peak = int(scores.argmax())
    others = np.abs(np.arange(len(scores)) - peak) > 60
    if scores[peak] < .8 or np.any(scores[others] > scores[peak] - .05):
        return None
    return anchor_y - (peak + top)


def merge_rows(rows, centers, offset):
    """Add visible rows by absolute position. None when a row may have been missed."""
    merged = list(rows)
    for y in centers:
        if all(abs(y + offset - row) > 50 for row in merged):
            merged.append(y + offset)
    merged.sort()
    gaps = np.diff(merged)
    # Rows are ~1 pitch apart, or ~1.45 across a header. A missed row leaves at least 2.
    if len(gaps) and (gaps.min() < 86 or gaps.max() > gaps.min() * 1.6):
        return None
    return merged


def find_numbered_row(task, serial_number, top):
    """Return the button of a row counted from the top, or None when it cannot be verified."""
    rows, offset, stalled, previous = [], 0, 0, None
    for _ in range(40):
        frame = task.frame
        buttons = task._book_proceed_buttons(frame)
        if not buttons:
            return None
        image, scale = normal(frame), guide_scale(frame)
        x = round(np.median([b.x + b.width / 2 for b in buttons]) / scale + 45.5)
        bottom = image.shape[0] - 130
        thumb = BossRows.thumb(image, x, top, bottom)
        centers = [center(b, frame) for b in buttons]
        if previous is None:
            # Counting only works from the first row.
            if len(buttons) < 3 or not thumb or thumb[0] > top + 8 or not 50 <= centers[0] - top <= 215:
                logger.info(f'guidebook rows: cannot count from the top, rows {centers} thumb {thumb}')
                return None
        else:
            moved = scrolled_distance(previous, image, top)
            if moved is None or moved < -3:
                logger.info(f'guidebook rows: scroll distance unclear {moved}')
                return None
            stalled = stalled + 1 if moved < 5 else 0
            if stalled >= 3:
                logger.info('guidebook rows: the list does not scroll')
                return None
            offset += moved
        rows = merge_rows(rows, centers, offset)
        if rows is None:
            logger.info(f'guidebook rows: uneven rows {centers} at offset {offset}')
            return None
        if len(rows) >= serial_number:
            y = rows[serial_number - 1] - offset
            fresh = task.next_frame()
            hits = [b for b in task._book_proceed_buttons(fresh) if abs(center(b, fresh) - y) <= 10]
            logger.info(f'guidebook rows: row {serial_number} at {y}, offset {offset}, verified {len(hits) == 1}')
            return hits[0] if len(hits) == 1 else None
        if not thumb or thumb[1] >= bottom - 4:
            logger.info(f'guidebook rows: only {len(rows)} rows, wanted {serial_number}')
            return None
        previous = image
        # A track click moves the near edge of the thumb there. Half a page keeps rows overlapping.
        y = min(bottom - 2, thumb[1] + round((thumb[1] - thumb[0] + 1) * .5))
        task.click(round(x * scale), round(y * scale), move=True, after_sleep=.8)
    return None
