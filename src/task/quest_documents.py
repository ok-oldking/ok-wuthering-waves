import re


_TRAIN_SCHEDULE = re.compile(
    r'列[车車]途[经經]站[点點]表|(?:train|express)\s+(?:stop(?:s| list)?|schedule|timetable)',
    re.IGNORECASE,
)


def close_train_schedule(task):
    """The station list shares its close icon with the party setup screen."""
    close = task.find_one('team_close', threshold=0.9)
    if not close:
        return False
    title = task.box_of_screen(0.22, 0.06, 0.78, 0.16)
    if not any(_TRAIN_SCHEDULE.search(line.name or '') for line in task.ocr(box=title, log=False) or []):
        return False
    task.click(close, after_sleep=0.6)
    return True
