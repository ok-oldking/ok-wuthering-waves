"""Chinese 16:9 F2 rows. Catalog IDs refer to original positions, never to filtered rows."""
import re
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np

from ok.feature.FeatureSet import read_feature_crops
from ok.task.exceptions import WaitFailedException
from src.task.BaseWWTask import TEAM_SCREEN_FEATURES

TARGETS = '_nest_targets'
TEMPLATES = Path(__file__).resolve().parents[2] / 'assets' / 'templates'
TACET = 'Which Tacet Suppression to Farm'
NEST = 'Tacet Discord Nest'
NIGHT = 'Nightmare Purification'
FARM = 'Which to Farm'
DAILY_PICKER = 'Guidebook Nest Selection'
LABELS = {NEST: '残象聚落', NIGHT: '梦魇聚落', TACET: '无音区'}
# One-based IDs, in the same order as the title strips and icon sheet.
NAMES = {
    NEST: ('荒弃平原残象聚落', '梦枢天罗残象聚落', '落渊南丘残象聚落',
           '盲望之塌残象聚落', '复生丘原残象聚落', '陷足流川残象聚落'),
    NIGHT: ('穗波市梦魇聚落', '三王峰梦魇聚落', '潮痕岩滩梦魇聚落',
            '受蚀地梦魇聚落', '千殁沉岛梦魇聚落'),
    TACET: ('无法地带无音区', '沉心域无音区', '烬心域无音区', '方擎西峰无音区', '玄幽东岳无音区',
            '落日堤屿无音区', '冰原运输港无音区', '加拉尔冠阶无音区', '隐喙深腹无音区', '陷足流川无音区',
            '哀恸谷无音区', '贝奥海域无音区', '黎乔利群岛无音区', '槲生半岛无音区', '悲叹墓岛无音区',
            '中曲台地无音区', '荒石高地无音区Ⅰ', '虎口山脉无音区', '怨鸟泽无音区', '归墟港市无音区',
            '荒石高地无音区Ⅱ', '无光之森无音区'),
}


def install_target_editor(task):
    locale = task.executor.locale
    if (locale.name() if hasattr(locale, 'name') else str(locale)) != 'zh_CN':
        return
    try:
        from src.gui.GuideTargetPicker import install_ui
        install_ui(task)
    except ImportError as exc:
        task.logger.info(f'F2 target editor unavailable: {exc}')


def label(group, number):
    return f'{number:02d}  {NAMES[group][number - 1]}'



@lru_cache(maxsize=4)
def template(name):
    features, *_ = read_feature_crops(TEMPLATES, adjust=False, target_category_name=name)
    if name not in features:
        raise RuntimeError(f'Missing F2 template {name}')
    return features[name].mat


@lru_cache(maxsize=3)
def catalog(group):
    # Two tiles per row. Each carries an icon, title and its packed icon alpha channel.
    sheet = template({NEST: 'guide_discord', NIGHT: 'guide_nightmare', TACET: 'guide_tacet'}[group])
    entries = []
    for index in range(len(NAMES[group])):
        y, x = index // 2 * 96, index % 2 * 336
        tile = sheet[y:y+96, x:x+336]
        icon = np.dstack((tile[:, :96], tile[32:64, 96:192].reshape(96, 96)))
        entries.append((icon, tile[:32, 96:332, 0].copy()))
    return entries


def similarity(region, sample):
    return float(cv2.matchTemplate(region, sample, cv2.TM_CCOEFF_NORMED).max())


class TargetNotFound(WaitFailedException):
    """The guide is still open. No travel button has been clicked."""


class GuideRows:
    """Identify the label next to a complete arrow, independent of row count or scroll position."""

    def __init__(self, frame, group):
        self.rows = {}
        self.thumb = None
        if frame is None or abs(frame.shape[1] / frame.shape[0] - 16/9) > .02:
            return
        image = cv2.resize(frame[:, :, :3], (1920, 1080))
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
        if group == TACET:
            track = image[212:952, 1867:1871].min(axis=2).mean(axis=1)
            bright = np.flatnonzero(track > 165)
            if 105 <= len(bright) <= 190 and bright[-1] - bright[0] < len(bright) + 5:
                self.thumb = (int(bright[0]) + 212, int(bright[-1]) + 212)
        arrow = cv2.cvtColor(template('boss_proceed'), cv2.COLOR_BGR2GRAY)
        scores = cv2.matchTemplate(gray[195:971, 1788:1870], arrow, cv2.TM_CCOEFF_NORMED)
        peaks = np.flatnonzero(scores.max(axis=1) >= .8)
        duplicates = set()
        for region in np.split(peaks, np.where(np.diff(peaks) > 12)[0] + 1):
            if not region.size:
                continue
            y = int(region[scores[region].max(axis=1).argmax()]) + 195 + arrow.shape[0] // 2
            if not 264 <= y <= 915:
                continue
            number = self.identify(gray, group, y)
            if number is None or number in duplicates:
                continue
            if number in self.rows:
                del self.rows[number]
                duplicates.add(number)
            else:
                self.rows[number] = y

    @staticmethod
    def identify(gray, group, y):
        samples = catalog(group)
        zone = gray[y-60:y-16, 881:1131]
        ranked = sorted(((similarity(zone, title), i) for i, (_, title) in enumerate(samples, 1)),
                        reverse=True)
        score, number = ranked[0]
        if score < .74:
            return None
        if group == TACET:
            # 荒石高地 I / II differ only in their suffix. Require both set icons as well.
            icons = cv2.cvtColor(samples[number-1][0], cv2.COLOR_BGRA2GRAY)
            for x, cy, c in ((782, y-29, 28), (819, y+23, 68)):
                patch = cv2.resize(icons[c-18:c+18, c-18:c+18], (31, 31))
                if similarity(gray[cy-22:cy+22, x-22:x+22], patch) < .60:
                    return None
        elif score - ranked[1][0] < .045:
            return None
        return number

    @classmethod
    def select(cls, task, number):
        if type(number) is not int or not 1 <= number <= len(NAMES[TACET]):
            raise ValueError(f'无音区编号超出范围 {number}')
        # Start at the expected group, then cover the entire track with overlapping pages.
        # A click on the track aligns the near edge of the thumb with the pointer.
        headers = sum(number > end for end in (1, 5, 10, 15))
        hint = 212 + 740 * ((number-.5)*153 + (headers+1)*68) / (22*153 + 5*68)
        goals = iter([hint, *np.linspace(284, 879, 8)])
        misses = 0
        task.sleep(.35)
        for _ in range(13):
            frame = task.frame
            page = cls(frame, TACET)
            y = page.rows.get(number)
            if y is not None:
                again = task.next_frame()
                checked = cls(again, TACET).rows.get(number)
                if checked is not None and again.shape == frame.shape and abs(y-checked) <= 3:
                    task.log_info('无音区已核对名称和套装图标 ' + label(TACET, number))
                    task.click_relative(.94, checked / 1080, after_sleep=1)
                    feature = task.wait_feature(['fast_travel_custom', 'gray_teleport', 'remove_custom',
                                                 *TEAM_SCREEN_FEATURES], time_out=10, settle_time=.5,
                                                raise_if_not_found=True)
                    return feature.name in TEAM_SCREEN_FEATURES
                task.sleep(.35)
                continue
            if not page.thumb:
                misses += 1
                if misses >= 3:
                    break
                task.sleep(.35)
                continue
            start, end = page.thumb
            mid = (start + end) / 2
            goal = next((v for v in goals if abs(v - mid) > 6), None)
            if goal is None:
                break
            edge = end + 2 if goal > mid else start - 2
            target = min(950, max(214, round(edge + goal - mid)))
            task.click_relative(.973, target / 1080, after_sleep=.45)
        task.screenshot(f'Tacet_{number}_not_found')
        raise TargetNotFound('未找到指定无音区 ' + label(TACET, number))


NEST_COUNT = re.compile(r'(?<![\d/／.+-])(\d+)\s*[/／]\s*(\d+)(?![\d/／.])')


def _nest_counts(task, frame, rows):
    counts = {}
    boxes = task.ocr(.45, .23, .63, .9, match=NEST_COUNT, frame=frame)
    for box in boxes or ():
        matches = NEST_COUNT.findall(box.name)
        if len(matches) != 1:
            continue
        current, total = map(int, matches[0])
        if total == 0 or current > total:
            continue
        center = (box.y + box.height/2) * 1080 / frame.shape[0]
        for number, y in rows.items():
            if abs(center - (y + 33)) <= 26:
                # Ambiguous progress on a single row is not evidence of completion.
                counts[number] = (current, total, box) if number not in counts else None
                break
    return counts


def find_selected_nest(task, group, target_type):
    wanted = task.config.get(TARGETS, {}).get(group, range(1, len(NAMES[group])+1))
    for _ in range(2):
        frame = task.frame
        rows = GuideRows(frame, group).rows
        if rows:
            break
        task.sleep(.35)
    if not rows:
        task.log_warning(f'{LABELS[group]}未识别到完整名称，跳过本页')
        task.screenshot('Nest_unknown_page')
        return
    # When every selected nightmare is on this page the next section is bosses.
    if (group == NIGHT and set(wanted).issubset(rows) and len(task.queues) > 1
            and task.queues[1].__name__ == 'go_nightmare_scroll'):
        task.queues.pop(1)
    candidates = [i for i in sorted(rows) if i in wanted and f'{group}:{i}' not in task._unreachable_nests]
    if not candidates:
        return
    counts = _nest_counts(task, frame, rows)
    again = task.next_frame()
    checked = GuideRows(again, group).rows
    latest = _nest_counts(task, again, checked) if checked else {}
    stable = {i: latest[i] for i in candidates
              if counts.get(i) and latest.get(i) and counts[i][:2] == latest[i][:2]
              and again.shape == frame.shape and abs(checked[i] - rows[i]) <= 3}
    missing = [label(group, i) for i in candidates if i not in stable]
    if missing:
        task.log_warning('未能核实聚落进度：' + '、'.join(missing))
        task.screenshot('Nest_progress_unconfirmed')
    for number in candidates:
        if number not in stable:
            continue
        current, total, box = stable[number]
        key = f'{group}:{number}'
        name = label(group, number)
        best = task._nest_progress.get(key)
        if best and (best[1] != total or current < best[0]):
            task.log_warning(f'{name} 进度异常，原为 {best[0]}/{best[1]}，现为 {current}/{total}')
            task.screenshot('Nest_progress_changed')
            continue
        if best is None or current > best[0]:
            task._nest_progress[key] = current, total
            task._nest_visits.pop(key, None)
        if current == total:
            continue
        visits = task._nest_visits.get(key, 0)
        if visits >= task.max_zero_progress_visits:
            task.log_warning(f'{name} 连续 {visits} 次没有进展，仍为 {current}/{total}')
            task._skip_stalled_nest(target_type(box, key))
            continue
        task._nest_visits[key] = visits + 1
        task.log_info(f'前往 {name}，进度 {current}/{total}，剩余 {total-current}')
        box.x = task.width_of_screen(.9)
        box.y = task.height_of_screen(checked[number] / 1080)
        box.width = box.height = 1
        return target_type(box, key)


TACET_ENTRY = re.compile(r'无音区|进入挑战|开启挑战')


def map_text(task):
    return ''.join(''.join(box.name.split()) for box in task.ocr(0.66, 0.80, 1, 0.99))


def locked(text):
    # A greyed-out 前往 still matches the travel button template.
    return '无法快速到达' in text or '信标未解锁' in text or '区域未开放' in text


def skip_locked_nest(task, target):
    key = getattr(target, 'cache_key', None)
    if key:
        # Both run modes clear this set on every start.
        task._unreachable_nests.add(key)
    task.screenshot('Nest_unreachable')
    return_to_world(task, f'地图提示无法前往，跳过本轮聚落 {key or ""}')
    return False


def return_to_world(task, label):
    # DailyTask can temporarily replace the nest's ensure_main with a no-op.
    # One Esc often only dismisses the right-hand map panel.
    task.log_info(f'{label}，确认返回大世界后继续')
    if not task.wait_in_team_and_world(esc=True, time_out=12, raise_if_not_found=False):
        task.screenshot('DailyRecovery_world_timeout')
        raise WaitFailedException('未能退出地图，停止本次导航')


def tacet_destination(task):
    # team_close also matches the X on the world map.
    if task.find_one('team_start_challenge'):
        return 'team'
    if locked(map_text(task)):
        return 'locked'
    button = task.find_one(['fast_travel_custom', 'gray_teleport'], threshold=0.7)
    if not button:
        return 'unknown'
    task.click(button, after_sleep=1)
    task.click_confirm(timeout=2)

    def arrived():
        if task.find_one('team_start_challenge'):
            return 'team'
        if task.in_team_and_world():
            return 'world'

    if task.find_one('team_start_challenge'):
        return 'team'
    if task.find_one(button.name, threshold=0.7):
        return 'locked' if locked(map_text(task)) else 'unknown'
    destination = task.wait_until(arrived, time_out=120, raise_if_not_found=False)
    if destination == 'world':
        if task.wait_until(lambda: task.find_f_with_text(TACET_ENTRY), time_out=5):
            task.send_key('f', after_sleep=1)
            if task.wait_feature('team_start_challenge', time_out=10):
                return 'team'
    return destination or 'unknown'
