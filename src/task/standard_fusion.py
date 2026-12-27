"""Manual standard fusion on the Simplified Chinese client."""
import re
from pathlib import Path

import cv2
import numpy as np

from ok.feature.FeatureSet import read_feature_crops
from src.Labels import Labels

TEMPLATES = Path(__file__).resolve().parents[2] / 'assets' / 'templates'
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
    # Preserve the small red badge when scaling up a low-resolution frame.
    interpolation = cv2.INTER_CUBIC if frame.shape[1] < 1920 else cv2.INTER_LINEAR
    image = cv2.resize(frame[:, :, :3], (1920, 1080), interpolation=interpolation)[:963, :1125]
    # Load by label so re-exporting from a different position still works.
    names = (Labels.echo_fusion_minus.value, Labels.echo_fusion_discard.value)
    features, *_ = read_feature_crops(TEMPLATES, adjust=False, target_category_name=names)
    if not all(name in features for name in names):
        return False
    minus, badge = (features[name].mat for name in names)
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


RESULT_AREA = (.31, .04, .69, .36)
WARNING_AREA = (.265, .40, .74, .51)
MATERIAL_WARNING = re.compile(
    r'消耗材料中包含(?:品质较高(?:和稀有度较高)?|稀有度较高)的声骸[，,]?请确认是否继续[？?]?'
)
CONFIRM_AREA = (.32, .515, .78, .78)


def result_visible(task):
    return any(b.name.strip() == '获得声骸' for b in task.ocr(*RESULT_AREA))


def after_submit(task):
    if result_visible(task):
        return 'result'
    frame = task.frame
    if frame is None:
        return None
    h, w = frame.shape[:2]
    panel = frame[int(.40*h):int(.52*h):4, int(.27*w):int(.73*w):4, :3]
    if not panel.size or (panel.min(axis=2) > 205).mean() < .6:
        return None
    buttons = [b for b in task.ocr(*CONFIRM_AREA) if text([b]) == '确认']
    if len(buttons) != 1:
        return None
    if not MATERIAL_WARNING.fullmatch(text(task.ocr(*WARNING_AREA))):
        task.screenshot('unknown_standard_fusion_warning', frame=frame)
        raise RuntimeError('未能核对标准融合提示，已停止，未点击确认')
    return buttons[0]


def finish_batch(task):
    # Only handle dialogs following this batch's Standard Fusion click.
    for attempt in range(5):
        screen = task.wait_until(lambda: after_submit(task), time_out=18, settle_time=.3)
        if not screen:
            raise RuntimeError('提交融合后未识别到确认弹窗或获得声骸页，已停止')
        if screen == 'result':
            break
        if attempt == 4:
            raise RuntimeError('融合确认弹窗反复出现，已停止')
        task.next_frame()
        button = after_submit(task)
        if button == 'result':
            break
        if not button:
            continue
        task.log_info('识别到融合弹窗，点击确认')
        task.click(button, after_sleep=.8)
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


def select_materials(task, before):
    # Settlement can leave a partial selection. The first toggle may clear
    # that remainder, so an empty panel isn't proof that inventory is empty.
    if before[1]:
        return before
    for attempt in range(2):
        left = task.ocr(*LEFT)
        if ('已弃置优先' not in text(left)
                or sum(b.name.strip() == '全选' for b in left) != 1):
            raise RuntimeError('未确认已弃置优先和全选，已停止')
        task.click_relative(.285, .918, after_sleep=1)
        result = task.wait_until(lambda: state(task), time_out=4, settle_time=.35)
        if not result:
            raise RuntimeError('未读到本批可融合次数，未提交')
        if result[1]:
            return result
        # Allow the inventory to refresh before treating a short batch as final.
        task.sleep(.6)
        task.next_frame()
        result = state(task)
        if not result:
            raise RuntimeError('无法复核剩余材料，未提交')
        if result[0] or attempt:
            return result
        task.log_info('全选后仍显示 0 件，重新全选核对')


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
        qty, times, _ = select_materials(task, before)
        if not times:
            task.log_info(f'全选复核后剩余 {qty} 件，不足一次融合，停留在标准融合页')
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
        finish_batch(task)
        return True

    @classmethod
    def run(cls, task):
        navigate(task)
        returned = False
        while cls.batch(task, returned=returned):
            returned = True
