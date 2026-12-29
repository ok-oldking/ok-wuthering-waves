"""Quest checklists can put metres exclusively under a single world star."""
import re

from src.task.quest_follow import follow_marker
from src.task.quest_hud import _DISTANCE


def has_checklist(objective):
    match = re.search(r'[(（]\s*(\d+)\s*[/／]\s*(\d+)\s*[)）]', objective or '')
    return bool(match and int(match[1]) < int(match[2]))


def checklist_hud(task, hud):
    objective, distance, elevation = hud
    if distance is not None or not has_checklist(objective):
        return hud
    marker = follow_marker(task.frame)
    if not marker:
        return hud
    label = marker.copy(x_offset=-marker.width, y_offset=marker.height,
                        width_offset=2 * marker.width, height_offset=marker.height * .45)
    for box in task.ocr(box=label, log=False) or []:
        match = _DISTANCE.fullmatch((box.name or '').strip())
        if match and abs(box.center()[0] - marker.center()[0]) < marker.width * .5:
            return objective, int(match[1]), elevation
    return hud
