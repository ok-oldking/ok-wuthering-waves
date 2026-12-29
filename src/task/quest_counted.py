"""Quest checklists can put metres exclusively under a single world star."""
import re

from src.task.quest_follow import follow_marker
from src.task.quest_hud import _DISTANCE
from src.task.quest_stars import checklist_star
from src.task.quest_story import player_idle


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


def approach_checklist(task, now, timeout):
    """Some NPC checklists give a direction only, with no numerical distance."""
    task._stop_all_movement()
    if not task._can_take_control() or not player_idle(task.executor):
        task.executor.sleep(.15)
        return
    marker = checklist_star(task.frame)
    if now - task._last_progress_time >= timeout:
        task._wait_for_player('stalled' if marker else 'marker')
        return
    if not marker:
        task.executor.sleep(.2)
        return
    x, y = marker.center()
    dx = x / task.width_of_screen(1) - .5
    behind = y > task.height_of_screen(.65)
    key = 's' if behind else ('w' if abs(dx) <= .09 else 'd' if dx > 0 else 'a')
    turn = behind or abs(dx) >= .27
    task.log_info(f'Approaching checklist star ({x}, {y}) via {key}')
    if (task.send_key(key, down_time=.22 if turn else .34, after_sleep=.08)
            and turn and task._can_take_control() and player_idle(task.executor)):
        task.middle_click(after_sleep=.22)
