"""Guarded Mac daily path. Never exchange Waveplates or run unrelated extras."""
import re

import cv2


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def claims(frame):
    """Five check marks in the 1080p Guidebook, excluding the chest and circle outlines."""
    require(frame.shape[:2] == (1080, 1920), 'Unexpected Guidebook size')
    marks = []
    for x in (742, 1002, 1262, 1522, 1782):
        white = frame[928:992, x-32:x+32, :3].min(axis=2) > 165
        marks.append(bool(400 < white.sum() < 850 and white[39:48, 28:35].sum() > 25
                          and white[26:34, 22:30].sum() > 30 and white[35:46, 11:20].sum() < 10))
    return marks


def world(task):
    return task.in_team()[0] and task.in_world() and not task.in_realm()


def read_daily(task, stage):
    require(world(task), 'Start in the open world')
    task.openF2Book('gray_book_quest')
    task.click(0.17, 0.12, after_sleep=1)
    points = task._wait_for_daily_points()
    require(points is not None, 'Unreadable activity')
    task.next_frame()
    require(task._read_daily_points() == points, 'Activity changed')
    require(any('活跃度' in b.name for b in task.ocr(.17, .88, .31, .93)), 'Expected Simplified Chinese activity')
    marks = claims(task.frame)
    require(cv2.imwrite(str(task.artifact_directory / (stage + '.png')), task.frame[840:1010, 180:1840]),
            'Could not save activity evidence')
    progress = task.ocr(.10, .10, .5, .75, match=re.compile(r'^(\d+)/180$'))
    used = int(progress[0].name.split('/')[0]) if len(progress) == 1 else None
    task.back(after_sleep=1)
    require(task.wait_until(lambda: world(task), time_out=10), 'Did not return from Guidebook')
    return dict(points=points, claimed=marks, used=used)


def snapshot(task, stage):
    from src.task.CultivationTask import CultivationTask

    state = read_daily(task, stage)
    task.executor.verified_game_language = 'zh_CN'
    cult = task.get_task_by_class(CultivationTask)
    cult.open_cultivation()
    current = cult.read_current_stamina()
    require(0 <= current <= 240, 'Unexpected Waveplates')
    task.back(after_sleep=1)
    require(task.wait_until(lambda: world(task), time_out=10), 'Did not return from cultivation')
    state['waveplates'] = current
    print('WW', stage, state, flush=True)
    return state


def reward_button(boxes, current, remaining):
    by_text = {}
    for box in boxes:
        by_text.setdefault(box.name.strip(), []).append(box)
    require(all(len(by_text.get(label, [])) == 1 for label in ('单倍领取', '双倍领取', '60', '120')),
            'Unknown claim options')
    cost = 120 if min(current, remaining) >= 120 else 60
    require(min(current, remaining) >= cost, 'Insufficient natural Waveplates or daily budget')
    for label, price, left, right in [('单倍领取', '60', 450, 900), ('双倍领取', '120', 1000, 1470)]:
        require(all(left < by_text[key][0].center()[0] < right for key in (label, price)),
                'Claim price is not aligned with option')
    return by_text['单倍领取' if cost == 60 else '双倍领取'][0], cost


def claim_waveplates(task, remaining):
    current, _, _ = task.get_stamina()
    task.next_frame()
    require(any('领取奖励' in b.name for b in task.ocr(.21, .27, .49, .38)), 'Unknown reward dialog')
    button, cost = reward_button(task.ocr(.22, .55, .77, .71), current, remaining)
    task.click(button, after_sleep=2)
    require(not task.find_one('gem_add_stamina', horizontal_variance=.4, vertical_variance=.05),
            'Unexpected refill prompt')
    return min(current, remaining) - cost >= 60, cost


def run_daily(task):
    from src.task.CultivationTask import CultivationTask

    before = snapshot(task, 'before')
    if before['points'] >= 100:
        require(all(before['claimed']), 'Check outstanding daily rewards manually')
        return dict(action='already_complete', before=before, spent=0)
    require(not all(before['claimed']), 'Activity disagrees with completed rewards')
    require(task.config.get('Which to Farm') == 'Cultivation Target', 'Expected cultivation profile')
    used = before['used']
    require(used is not None and 0 <= used <= 180, 'Uncertain Waveplate progress')
    spent = 0
    if used < 180:
        require(before['waveplates'] >= 180 - used, 'Insufficient natural Waveplates')
        cult = task.get_task_by_class(CultivationTask)
        spent = cult.farm_cultivation(daily=True, used_stamina=used)
        require(used + spent == 180, 'Unexpected cultivation spend')
    ready = read_daily(task, 'ready')
    require(ready['used'] == 180, 'Daily Waveplate objective unconfirmed')
    if not all(ready['claimed']):
        task.openF2Book('gray_book_quest')
        task.click(.17, .12, after_sleep=1)
        options = task.ocr(.84, .82, .99, .96, match=re.compile('^一键领取$'))
        require(len(options) == 1, 'No unique daily claim')
        task.click(options[0], after_sleep=2)
        task.ensure_main(time_out=10)
    after = snapshot(task, 'after')
    require(after['points'] >= 100 and all(after['claimed']), 'Incomplete rewards')
    return dict(action='completed', before=before, after=after, spent=spent)
