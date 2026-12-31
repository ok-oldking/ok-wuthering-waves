"""Horizontal movement in the fixed-camera train corridor."""
import re

import numpy as np


_FORWARD = re.compile(r'继续向前|繼續向前|(?:keep moving|continue|move) forward', re.I)


def corridor_offset(task, objective, frame):
    """Signed distance of the train star from screen center, in screen widths."""
    if not _FORWARD.fullmatch((objective or '').strip()) or frame is None:
        return None
    h, w = frame.shape[:2]
    # The chandelier can match both the world icon and a gold minimap marker.
    # The bright compass/arrow of a real minimap is absent in this scene.
    corner = frame[int(.026 * h):int(.197 * h), int(.019 * w):int(.116 * w), :3]
    if np.count_nonzero(corner.min(axis=2) > 220) > corner.shape[0] * corner.shape[1] * .001:
        return None
    stars = []
    for _, box in task.world_marker_candidates(frame):
        x, y = box.center()
        if (.028 * h <= box.height <= .039 * h and .87 <= box.width / box.height <= 1.15
                and .44 * h <= y <= .62 * h):
            stars.append(x / w - .5)
    return stars[0] if len(stars) == 1 else None


def corridor_progress(task, wait, entry):
    """Near arrival a one-metre change needs independent evidence of movement."""
    if entry is None or wait.reason != 'stalled' or wait.distance not in (4, 5):
        return None
    offset = corridor_offset(task, wait.objective, task.frame)
    if (offset is None or offset * entry <= 0 or abs(entry) - abs(offset) < .05
            or not task.in_playable_world() or not task.is_main_quest_tracked()
            or task.find_one('revive_confirm_hcenter_vcenter', threshold=.8)):
        return None
    objective, distance, elevation = task.read_quest_hud()
    if objective != wait.objective or distance is None or distance >= wait.distance or elevation:
        return None
    return objective, distance, elevation, task._has_prompt(), ('corridor', round(offset, 2))


def walk_corridor(task, distance):
    if distance is None or not 0 <= distance <= 12:
        return False
    offset = corridor_offset(task, task._last_objective, task.frame)
    if offset is None:
        return False
    task._stop_all_movement()
    task._no_marker_since = 0.0
    previous = task._corridor_step
    if previous and distance >= previous[0] and abs(offset) >= previous[1] - .015:
        if previous[2] >= 2:
            task._wait_for_player('stalled', distance)
            return True
        attempts = previous[2] + 1
    else:
        attempts = 1
    task._corridor_step = distance, abs(offset), attempts
    task.info_set('Status', 'Approaching marker')
    # This camera cannot be recentered. Recheck the HUD after each lateral step.
    if abs(offset) > .035:
        task.send_key('d' if offset > 0 else 'a', down_time=.38 if distance >= 3 else .15)
    task._last_ocr_time = 0.0
    task.sleep(.25)
    return True
