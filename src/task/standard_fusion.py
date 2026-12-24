"""Manual standard fusion on the Simplified Chinese client."""
import re
from pathlib import Path

import cv2
import numpy as np

DATA = Path(__file__).resolve().parents[2] / 'assets' / 'echo_fusion'
PANEL = (.655, .778, .92, .983)
LEFT = (.01, .873, .34, .985)


def text(rows):
    return ''.join(''.join(b.name.split()) for b in rows)


def state(task):
    rows = task.ocr(*PANEL)
    words = text(rows)
    amount = re.search(r'材料[（(]?(\d{1,3})/100', words)
    times = re.search(r'融合次数[:：]?(\d{1,2})', words)
    buttons = [b for b in rows if b.name.strip() == '标准融合']
    if not amount or not times or len(buttons) != 1:
        return None
    qty, n = int(amount[1]), int(times[1])
    if qty > 100 or n != qty // 5:
        return None
    return qty, n, buttons[0]


def visible_discarded(frame):
    # Check the red discard badge next to each fully visible selected stack.
    if frame is None or abs(frame.shape[1] / frame.shape[0] - 16 / 9) > .02:
        return False
    image = cv2.resize(frame[:, :, :3], (1920, 1080))[:963, :1125]
    minus, badge = [cv2.imdecode(np.frombuffer((DATA / f'{name}.png').read_bytes(), np.uint8), 1)
                    for name in ('minus', 'discard')]
    if minus is None or badge is None:
        return False
    scores = cv2.matchTemplate(image, minus, cv2.TM_CCOEFF_NORMED)
    y, x = np.where((scores > .78) & (scores == cv2.dilate(scores, np.ones((15, 15), np.uint8))))
    seen = 0
    for i, j in zip(y, x):
        if i + 87 >= image.shape[0]:
            continue
        region = image[i+53:i+88, max(0, j-7):j+28]
        if region.shape[1] < badge.shape[1] or cv2.matchTemplate(region, badge, cv2.TM_CCOEFF_NORMED).max() < .74:
            return False
        seen += 1
    return seen > 0


def wait_text(task, area, label, click=False):
    boxes = task.wait_ocr(*area, match=re.compile('^' + label + '$'), time_out=5, settle_time=.25)
    if not boxes or len(boxes) != 1:
        raise RuntimeError(f'未能确认「{label}」，已停止')
    if click:
        task.click(boxes[0], after_sleep=1)


def navigate(task):
    task.ensure_main()
    task.send_key('esc', after_sleep=1)
    wait_text(task, (.43, .08, .97, .86), '数据坞', True)
    title = (0, 0, .26, .17)
    if not task.wait_ocr(*title, match=re.compile(r'数据坞|数据融合|声骸图鉴|合鸣图鉴|余音结晶'),
                         time_out=6, settle_time=.3):
        raise RuntimeError('未确认数据坞页面，未执行融合')
    task.click_relative(.04, .55, after_sleep=1)
    wait_text(task, title, '数据融合')
    wait_text(task, (.38, .06, .74, .19), '标准融合', True)
    wait_text(task, (.39, .833, .67, .98), '标准融合', True)


QUALITY = '消耗材料中包含品质较高的声骸请确认是否继续'
RESULT_AREA = (.31, .04, .69, .36)


def result_visible(task):
    return any(b.name.strip() == '获得声骸' for b in task.ocr(*RESULT_AREA))


def after_submit(task):
    if result_visible(task):
        return 'result'
    msg = re.sub(r'[,，?？。！!]', '', text(task.ocr(.265, .40, .74, .51)))
    if msg != QUALITY:
        return None
    right = task.ocr(.55, .59, .77, .67)
    left = task.ocr(.235, .59, .45, .67)
    if len(right) == len(left) == 1 and text(right) == '确认' and text(left) == '取消':
        return right[0]


def finish_batch(task):
    screen = task.wait_until(lambda: after_submit(task), time_out=14, settle_time=.25)
    if not screen:
        raise RuntimeError('未识别到高品质声骸提示或获得声骸页，未点击其他弹窗')
    if not isinstance(screen, str):
        task.next_frame()
        screen = after_submit(task)
        if not screen or isinstance(screen, str):
            raise RuntimeError('确认弹窗已经变化，停止融合')
        task.log_info('识别到高品质声骸提示，确认本批融合')
        task.click(screen, after_sleep=.5)
    if not task.wait_until(lambda: result_visible(task), time_out=18, settle_time=.7):
        raise RuntimeError('未确认获得声骸，停止后续操作')
    task.sleep(1.5)
    task.next_frame()
    if result_visible(task):
        task.click_relative(.496, .972, after_sleep=1)
    page = task.wait_until(lambda: state(task), time_out=4, settle_time=.35)
    if not page and result_visible(task):
        task.send_key('esc', after_sleep=1)
        page = task.wait_until(lambda: state(task), time_out=6, settle_time=.35)
    if not page:
        raise RuntimeError('结算后未返回标准融合页，已停止')
    task.log_info('已完成本批融合并返回标准融合页')
    return page


class StandardFusion:
    @staticmethod
    def batch(task, returned=False):
        before = task.wait_until(lambda: state(task), time_out=5, settle_time=.25)
        if not before or (not returned and before[0] != 0):
            raise RuntimeError('未确认空白标准融合页，已停止')
        left = task.ocr(*LEFT)
        if before[0] and '已弃置优先' not in text(left):
            raise RuntimeError('结算后排序已变化，停止融合')
        if '已弃置优先' not in text(left):
            # Choose the sorting preference, then read it back on the closed control.
            task.click_relative(.13, .918, after_sleep=.6)
            wait_text(task, (.052, .50, .224, .89), '已弃置优先', True)
            left = task.ocr(*LEFT)
        select = [b for b in left if b.name.strip() == '全选']
        if '已弃置优先' not in text(left) or len(select) != 1:
            raise RuntimeError('未确认已弃置优先和全选，已停止')
        if not before[0]:
            task.click_relative(.285, .918, after_sleep=1)
        result = task.wait_until(lambda: state(task), time_out=4, settle_time=.25)
        if not result:
            raise RuntimeError('未读到本批可融合次数，未提交')
        qty, times, _ = result
        if not times:
            task.log_info('当前不足一次标准融合，结束')
            return False
        if not visible_discarded(task.frame):
            raise RuntimeError('当前选中的声骸未能全部核对可见弃置标记，停止融合')
        task.next_frame()
        check = state(task)
        if (not check or check[:2] != (qty, times) or not visible_discarded(task.frame)
                or '已弃置优先' not in text(task.ocr(*LEFT))):
            raise RuntimeError('融合前界面变化，已停止')
        task.log_info(f'本批已选择 {qty} 件，可标准融合 {times} 次')
        task.click(check[2], after_sleep=.8)
        page = finish_batch(task)
        return qty == 100 or page[1] > 0

    @classmethod
    def run(cls, task):
        navigate(task)
        for index in range(100):
            if not cls.batch(task, returned=index > 0):
                task.ensure_main()
                return
        raise RuntimeError('融合批次异常，已停止')
