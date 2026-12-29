import cv2

from src.task.quest_combat import fight_distance


def marked_enemy(task, hud):
    """Recover thin, dim health bars above nearby marked quest enemies."""
    distance = fight_distance(hud)
    if distance is None or distance > 30 or not task.is_main_quest_tracked():
        return False
    frame = task.frame
    h, w = frame.shape[:2]
    for _, star in task.world_marker_candidates(frame):
        if not (.024 * h <= star.height <= .04 * h and .8 <= star.width / star.height <= 1.25):
            continue
        x, y = star.center()
        left, right = max(0, x - int(.11 * h)), min(w, x + int(.11 * h))
        above = frame[max(0, y - int(.20 * h)):y - star.height, left:right]
        if not above.size:
            continue
        mask = cv2.inRange(above, (35, 36, 142), (112, 102, 245))
        for bx, _, bw, bh, area in cv2.connectedComponentsWithStats(mask)[2][1:]:
            if (.002 * h <= bh <= .009 * h and .045 * h <= bw <= .16 * h
                    and bw >= 10 * bh and area >= .85 * bw * bh
                    and abs(left + bx + bw / 2 - x) <= .045 * h):
                return True
    return False
