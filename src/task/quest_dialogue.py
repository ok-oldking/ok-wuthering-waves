"""Verify letterboxed dialogue when the only text is a right-hand reply."""

import numpy as np


def has_dialogue_toolbar(frame, y):
    """Three bright controls on the skip button's row, anchored to the right."""
    h, w = frame.shape[:2]
    radius = round(.024 * h)
    if radius < 2 or not .14 * h <= y <= .20 * h:
        return False
    for offset in (.084, .151, .218):
        x = w - round(offset * h)
        patch = frame[y-radius:y+radius, x-radius:x+radius, :3]
        white = np.all(patch > 225, axis=2)
        # Reject uniformly bright scenery and patches without a dark margin.
        margin = max(1, radius // 5)
        if not .11 <= white.mean() <= .56 or white[:margin].mean() > .25:
            return False
    return True


def letterbox_choice_skip(task):
    if not task.config.get('Skip Dialog', True) or task._skip_at_entry:
        return None
    frame = task.frame
    h, w = frame.shape[:2]
    if frame[:h // 14].mean() > 12 or frame[-h // 14:, :w // 2].mean() > 12:
        return None
    skip = task.find_skip()
    if not skip or skip.name != 'skip_dialog_new':
        return None
    x, y = skip.center()
    if x > .12 * w or not .14 * h <= y <= .20 * h:
        return None
    if has_dialogue_toolbar(frame, y):
        return skip
    # On a bright background the top controls can blend in. Require an F
    # prompt, a speech bubble and actual reply text on the same row.
    area = task.box_of_screen(.56, .35, .96, .8)
    prompt = task.find_one('pick_up_f_hcenter_vcenter', box=area, threshold=.85)
    if not prompt:
        return None
    px, py = prompt.center()
    if px + .09 * h >= .98 * w:
        return None
    reply = task.box_of_screen((px + .035 * h) / w, py / h - .027, .98, py / h + .027)
    bubble = task.find_one('dialog_3_dots', box=reply, threshold=.60)
    if not bubble or not .04 * h < bubble.center()[0] - px < .09 * h:
        return None
    if any(len((b.name or '').strip()) >= 2 and b.center()[0] > bubble.center()[0]
           for b in task.ocr(box=reply, log=False) or []):
        return skip
    return None
