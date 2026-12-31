def has_mapless_quest_hud(task):
    """Confirm the reduced HUD used after the train cutscene."""
    if not task.is_main_quest_tracked():
        return False
    if sum(bool(task.find_one(key, threshold=0.7)) for key in ('t', 'e', 'r', 'q')) < 3:
        return False
    objective, distance, _ = task.read_quest_hud()
    return bool(objective and distance is not None and task.find_world_quest_marker())
