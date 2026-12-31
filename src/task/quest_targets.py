"""Pair checklist directions with their own distances, not the first HUD row."""

import re

from src.task.quest_story import player_idle
from src.task.quest_stars import checklist_star
from src.task.quest_hud import _DISTANCE, _OPTIONAL
from src.task.quest_stars import quest_stars


def checklist_progress(text):
    match = re.search(r'[(（]\s*(\d+)\s*[/／]\s*(\d+)\s*[)）]', text or '')
    return tuple(map(int, match.groups())) if match else None


def has_checklist(objective):
    count = checklist_progress(objective)
    return bool(count and count[0] < count[1])


def select_checklist_target(task, boxes, hud):
    objective, distance, elevation = hud
    if not has_checklist(objective) or any(_OPTIONAL.search(b.name or '') for b in boxes or []):
        return hud, None
    distances = [int(m[1]) for b in boxes or [] if (m := _DISTANCE.search(b.name or ''))]
    if distance is not None and len(distances) < 2:
        return hud, None
    stars = quest_stars(task.frame)
    if not stars:
        return hud, None
    if len(distances) > 1 or distance is None:
        labeled = []
        for star in stars[:5]:
            label = star.copy(x_offset=-star.width, y_offset=star.height,
                              width_offset=2 * star.width, height_offset=star.height * .45)
            for line in task.ocr(box=label, log=False) or []:
                match = _DISTANCE.fullmatch((line.name or '').strip())
                if match and abs(line.center()[0] - star.center()[0]) < star.width * .5:
                    value = int(match[1])
                    if not distances or any(abs(value - d) <= 1 for d in distances):
                        labeled.append((value, star))
        if labeled:
            value, star = min(labeled, key=lambda pair: pair[0])
            return (objective, value, elevation), star
    marker = min(stars, key=lambda b: abs(b.center()[0] - task.frame.shape[1]/2))
    return (objective, min(distances, default=distance), elevation), marker


def checklist_recovery(task, wait):
    if (wait.reason not in ('marker', 'screen') or not task.in_playable_world()
            or not task.is_main_quest_tracked()
            or task.find_one('revive_confirm_hcenter_vcenter', threshold=.8)):
        return None
    objective, distance, elevation = task.read_quest_hud()
    if distance is not None or not has_checklist(objective):
        return None
    marker = checklist_star(task.frame)
    if marker:
        return objective, None, elevation, task._has_prompt(), tuple(v // 40 for v in marker.center())


def approach_checklist(task, now, timeout, distance=None, target=None):
    """Some NPC checklists give a direction only, with no numerical distance."""
    task._stop_all_movement()
    if not task._can_take_control() or not player_idle(task.executor):
        task.executor.sleep(.15)
        return
    marker = target or checklist_star(task.frame)
    if now - task._last_progress_time >= timeout:
        task._wait_for_player('stalled' if marker else 'marker', distance)
        return
    if not marker:
        task.executor.sleep(.2)
        return
    task._last_ocr_time = 0.0
    x, y = marker.center()
    dx = x / task.width_of_screen(1) - .5
    behind = y > task.height_of_screen(.65)
    key = 's' if behind else ('w' if abs(dx) <= .09 else 'd' if dx > 0 else 'a')
    turn = behind or abs(dx) >= .27
    task.log_info(f'Approaching checklist star ({x}, {y}) via {key}')
    if (task.send_key(key, down_time=.22 if turn else .34, after_sleep=.08)
            and turn and task._can_take_control() and player_idle(task.executor)):
        task.middle_click(after_sleep=.22)
