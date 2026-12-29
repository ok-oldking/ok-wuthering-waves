"""Use escort steering for an ordinary destination obstructed by a door frame."""
from src.task.quest_follow import follow_marker
from src.task.quest_story import player_idle


def steer_past_obstacle(task, now, distance, timeout):
    track = getattr(task, '_follow_track', None)
    if not track or distance is None or distance <= 4:
        return False
    if track.blocked_distance is not None and distance <= track.blocked_distance - 2:
        track.attempts = 0
        track.blocked_distance = None
        track.anchor = None
        track.rejected = None
        track.turned = False
    if not track.attempts:
        # Until the first verified collision, leave ordinary navigation alone.
        # advance rechecks this evidence before releasing W and sidestepping.
        if not track._stationary_side(task, now, distance):
            return False
    if not task._can_take_control() or not player_idle(task.executor):
        task._stop_all_movement()
        track.anchor = None
        task.executor.sleep(.15)
        return True
    if not follow_marker(task.frame):
        task._stop_all_movement()
        track.anchor = None
        task.executor.sleep(.15)
        return True
    track.advance(task, now, distance, timeout)
    return True
