"""Recover a white skip glyph over a nearly white sky."""

import cv2

from src.task.quest_dialogue import has_dialogue_toolbar


def bright_icon(image):
    mask = cv2.inRange(image, (249, 249, 249), (255, 255, 255))
    return cv2.cvtColor(mask, cv2.COLOR_GRAY2BGR)


def bright_story_skip(task):
    if not task.config.get('Skip Dialog', True):
        return None
    frame = task.frame
    h, w = frame.shape[:2]
    if frame[:h // 14].mean() > 12 or frame[-h // 14:, :w // 2].mean() > 12:
        return None
    skip = task.find_one('skip_dialog_new', threshold=.80, frame_processor=bright_icon)
    if skip:
        x, y = skip.center()
        if x < .12 * w and has_dialogue_toolbar(frame, y):
            return skip
    return None
