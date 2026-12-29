import re

from src.task.quest_story import player_idle


_DIARY = re.compile(r'日记|日記|Diary|Diario|일기', re.I)
_HOLD = re.compile(r'请长按|請長按|(?:please )?(?:press and )?hold|长按|長按|長押し|길게 누르기|mantén pulsado', re.I)


def diary_hold(task, frame):
    h, w = frame.shape[:2]
    # Left mouse button is yellow. Right button and palm must both be white.
    b, g, r = frame[round(.806*h), round(.375*w), :3]
    if not (b < 125 and g > 170 and r > 215
            and frame[round(.806*h), round(.38*w), :3].min() > 200
            and frame[round(.819*h), round(.378*w), :3].min() > 200):
        return False
    label = task.box_of_screen(.38, .778, .55, .849)
    return any(_HOLD.fullmatch((line.name or '').strip()) for line in task.ocr(box=label, log=False) or [])


def close_story_diary(task):
    wait = task._manual_wait
    if (not task.config.get('Skip Dialog', True) or (wait and wait.reason != 'screen')
            or not task._can_take_control() or not player_idle(task.executor)):
        return False
    frame = task.frame
    h, w = frame.shape[:2]
    if frame[:h//14].mean() > 12 or frame[-h//14:, :w//2].mean() > 12:
        return False
    area = task.box_of_screen(.925, .13, .985, .21)
    close = task.find_one('team_close', box=area, threshold=.71)
    if close:
        title = task.box_of_screen(.395, .17, .605, .233)
        if not any(_DIARY.fullmatch((line.name or '').strip()) and abs(line.center()[0] - w/2) < .035*w
                   for line in task.ocr(box=title, log=False) or []):
            return False
    elif not diary_hold(task, frame):
        task._diary_action = None
        return False
    action = 'close' if close else 'hold'
    if getattr(task, '_diary_action', None) == action:
        return False
    if wait and not wait.confirm(('diary', action)):
        task.executor.sleep(.4)
        return True
    if not task._can_take_control() or not player_idle(task.executor):
        if wait:
            wait.confirm(None)
        return False
    task._taking_control = wait is not None
    try:
        task._diary_action = action
        if close:
            if not task.click_box(close, after_sleep=0):
                return False
            task._control_taken()
            task.log_info('Closed story diary')
        else:
            task.mouse_down()
            try:
                task._control_taken()
                task.log_info('Holding left mouse for diary prompt')
                for _ in range(25):
                    if not task._can_take_control() or not player_idle(task.executor):
                        break
                    task.executor.sleep(.1)
            finally:
                task.mouse_up()
        task.executor.sleep(.6)
        return True
    finally:
        task._taking_control = False
