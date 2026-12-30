def is_new_waypoint(previous_m: int | None, current_m: int, marker_missing_s: float) -> bool:
    """Recognize a new waypoint when a story objective keeps the same name."""
    if previous_m is None:
        return False
    increase = current_m - previous_m
    if increase >= 20:
        return True
    # Short story legs can go from 7 m to 26 m after a scripted interlude.
    # Require a sustained gap near arrival so ordinary detours don't reset the timer.
    return previous_m <= 12 and marker_missing_s >= 2.0 and increase >= 10
