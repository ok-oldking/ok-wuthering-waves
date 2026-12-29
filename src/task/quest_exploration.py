import re

from src.task.quest_hud import _DISTANCE


def labeled_exploration_marker(task, objective):
    """Exploration objectives can put the distance under the star instead of in the HUD."""
    if not re.search(r'探索|\bexplore\b', objective, re.IGNORECASE):
        return None, None
    size = task.height_of_screen(0.033)
    candidates = sorted(task.world_marker_candidates(), key=lambda pair: abs(pair[1].height - size))
    for _, marker in candidates[:6]:
        if not (0.78 * size <= marker.height <= 1.25 * size and 0.85 <= marker.width / marker.height <= 1.17):
            continue
        label = marker.copy(x_offset=-marker.width, y_offset=marker.height * 0.9,
                            width_offset=2 * marker.width, height_offset=0)
        for box in task.ocr(box=label, log=False) or []:
            match = _DISTANCE.fullmatch((box.name or '').strip())
            if match and abs(box.center()[0] - marker.center()[0]) < marker.width * 0.5:
                return marker, int(match.group(1))
    return None, None
