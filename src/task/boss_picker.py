"""F2 portrait catalog and verified row lookup for the Simplified Chinese client."""
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from ok import Box, Config
from ok.feature.FeatureSet import read_feature_crops
from src.Labels import Labels

TEMPLATES = Path(__file__).resolve().parents[2] / 'assets' / 'templates'
CUSTOM = Path(Config.config_folder) / 'boss_picker'
WEEKLY, FIELD = 'Weekly Challenge', 'Boss Challenge'
KEYS = {WEEKLY: 'Which Weekly Boss to Teleport', FIELD: 'Which Boss Challenge to Teleport'}
LABELS = {WEEKLY: '战歌重奏', FIELD: '讨伐强敌'}
# These are stable identifiers. New targets go into a separate append-only store.
NAMES = {
    WEEKLY: ('划定时代之锚', '定序诸理之律', '失坠困咎之庭', '虚妄诞生之种', '星海迷途之扉',
             '烬夜天启之章', '命途断章之轮', '彼世猩红之幕', '时序命定之争', '无冠巨像之心',
             '无序边境之火', '昔日咏叹之钟'),
    FIELD: ('刻托', '波莱莫斯', '天傀劫煞', '万囮牢·朽躯', '梦魔亚当·重锤', '无铭探索者',
            '海维夏', '炉芯机骸', '海之女', '伪作的神王', '芬莱克', '荣耀狮像', '叹息古龙',
            '罗蕾莱', '异构武装', '无归的谬误', '无冠者', '朔雷之鳞', '云闪之鳞', '燎照之骑',
            '飞廉之猩', '哀声鸷', '无常凶鹭', '辉萤军势', '聚械机偶')
}
PROFILES = {'芬莱克': 'Fenrico', '无铭探索者': 'Nameless Explorer', '海维夏': 'Hyvatia',
            '荣耀狮像': 'Lioness of Glory', '罗蕾莱': 'Lorelei', '异构武装': 'Sentry Construct',
            '无归的谬误': 'Fallacy of No Return'}


@lru_cache(maxsize=3)
def _templates(names):
    features, *_ = read_feature_crops(TEMPLATES, adjust=False, target_category_name=names)
    missing = [name for name in names if name not in features]
    if missing:
        raise RuntimeError(f'缺少 F2 图鉴模板 {missing[0]}，请检查图鉴文件')
    return tuple(features[name].mat for name in names)


def catalog(mode):
    group = 'weekly' if mode == WEEKLY else 'field'
    labels = tuple(f'boss_picker_{group}_{i:02}' for i in range(1, len(NAMES[mode]) + 1))
    samples = _templates(labels)
    if any(sample.shape != (112, 448, 3) for sample in samples):
        raise RuntimeError('Boss 图鉴尺寸异常，请检查图鉴文件')
    entries = dict(enumerate(zip(NAMES[mode], samples), start=1))
    for path in sorted(CUSTOM.glob(('weekly' if mode == WEEKLY else 'field') + '_*.png')):
        parts = path.stem.split('_', 2)
        if len(parts) == 3 and parts[1].isdigit() and int(parts[1]) >= 1000:
            image = cv2.imdecode(np.frombuffer(path.read_bytes(), np.uint8), 1)
            if image is None or image.shape != (112, 448, 3) or int(parts[1]) in entries:
                raise RuntimeError('补录的 Boss 图片异常或编号重复')
            entries[int(parts[1])] = parts[2], image
    return entries


IDS = {WEEKLY: '_weekly_portrait', FIELD: '_field_portrait'}


def selected(config):
    mode = config.get('Teleport to Boss')
    if mode not in IDS:
        return None
    code = config.get(IDS[mode], 0)
    if not code:
        return None
    entry = catalog(mode).get(code)
    if not entry:
        raise RuntimeError('图鉴中找不到已选目标，请重新选择')
    return mode, code, *entry


def profile(config):
    target = selected(config)
    if target:
        mode, _, name, _ = target
        return PROFILES.get(name, 'Other') if mode == FIELD else 'Other'


def guide_scale(frame):
    if frame is None or not frame.size or frame.ndim < 3 or frame.shape[2] < 3:
        raise RuntimeError('未获取到游戏画面')
    h, w = frame.shape[:2]
    return min(w / 1920, h / 1080)


def normal(frame):
    # F2 keeps the row pitch and expands the viewport on the longer axis.
    scale = guide_scale(frame)
    h, w = frame.shape[:2]
    return cv2.resize(frame[:, :, :3], (round(w / scale), round(h / scale)))


def score(zone, template):
    return float(cv2.matchTemplate(zone, template, cv2.TM_CCOEFF_NORMED).max())


def matches(image, y, sample):
    # Exclude hover borders, section headers and the weekly suffix shared by every entry.
    if y < 264 or y > image.shape[0] - 164:
        return False
    faces = cv2.matchTemplate(image[y-48:y+48,757:image.shape[1]-1065],
                              sample[15:97,15:97], cv2.TM_CCOEFF_NORMED)
    _, face, _, (x, _) = cv2.minMaxLoc(faces)
    if face < .80:
        return False
    offset = x - 8
    # 朔雷之鳞 and 云闪之鳞 share a similar portrait and suffix.
    prefix = score(image[y-62:y-11,878+offset:955+offset], sample[2:38,139:189])
    title = score(image[y-62:y-11,878+offset:1125+offset], sample[2:38,135:363])
    return prefix >= .73 and title >= .77


def center(button, frame):
    return round((button.y + button.height/2) / guide_scale(frame))


class BossRows:
    @staticmethod
    def locate(task, frame, sample, mode=None):
        image = normal(frame)
        scale = guide_scale(frame)
        top = 272 if mode == WEEKLY else 214
        # Search the entire visible right column, including extra rows on tall screens.
        left = round(1748 * scale)
        box = Box(left, round(top * scale), frame.shape[1] - left - round(65 * scale),
                  frame.shape[0] - round((top + 130) * scale))
        rows = task.find_feature('boss_proceed', box=box, threshold=.8, frame=frame)
        found = [b for b in rows if matches(image, center(b, frame), sample)]
        if len(found) > 1:
            raise RuntimeError('同名同头像目标不唯一，停止传送')
        return image, rows, found[0] if found else None

    @staticmethod
    def thumb(image, x, top, bottom):
        # The track is just to the right of the challenge buttons.
        if x < 2 or x + 2 > image.shape[1]:
            return None
        track = image[top:bottom+1, x-2:x+2].min(axis=2).mean(axis=1)
        bright = np.flatnonzero(track > 165)
        if 36 <= len(bright) < len(track) and bright[-1] - bright[0] < len(bright) + 5:
            return int(bright[0]) + top, int(bright[-1]) + top

    @classmethod
    def select(cls, task, mode, name, sample):
        task.sleep(.2 if mode == FIELD else .5)
        previous = None
        stalled = missing = 0
        reset = hinted = False
        fine_scroll = False
        top = 272 if mode == WEEKLY else 214
        # Safety limit only. Termination normally follows a hit or the actual track end.
        for _ in range(60):
            frame = task.frame
            image, rows, hit = cls.locate(task, frame, sample, mode)
            if hit is not None:
                again = task.next_frame()
                _, _, checked = cls.locate(task, again, sample, mode)
                if (checked is not None and frame.shape == again.shape
                        and abs(checked.y - hit.y) <= 3 and abs(checked.x - hit.x) <= 3):
                    return checked
                task.sleep(.4)
                continue
            if not rows:
                missing += 1
                if missing >= 3:
                    raise RuntimeError('没有识别到 F2 挑战按钮，已停止')
                task.sleep(.35)
                continue
            missing = 0
            scale = guide_scale(frame)
            bottom = image.shape[0] - 130
            x = round(np.median([b.x + b.width/2 for b in rows]) / scale + 45.5)
            thumb = cls.thumb(image, x, top, bottom)
            # A one-pixel button jitter must not reset the scan to the top.
            strip = image[top:bottom:4, 750:-120:6]
            if previous is not None:
                old_shape, old_thumb, old_strip = previous
                if old_shape != frame.shape:
                    reset = hinted = False
                    fine_scroll = False
                    stalled = 0
                elif thumb and old_thumb:
                    movement = thumb[0] - old_thumb[0]
                    stalled = stalled + 1 if abs(movement) <= 3 else 0
                    if reset and not fine_scroll and movement > .75 * (old_thumb[1] - old_thumb[0]):
                        # Some clients jump a whole page on a track click. Rows
                        # clipped at both edges need a fresh pass in smaller steps.
                        task.log_info('图鉴翻页跨度过大，回到顶部改用小步滚动')
                        reset = False
                        fine_scroll = True
                else:
                    stalled = stalled + 1 if cv2.absdiff(strip, old_strip).mean() < 2 else 0
            previous = frame.shape, thumb, strip.copy()
            if stalled >= 4:
                raise RuntimeError(f'「{name}」列表未移动，已尝试滚动条和滚轮')
            if thumb:
                start, end = thumb
                size = end - start + 1
                task.log_info(f'{LABELS[mode]}查找「{name}」，可见 {len(rows)} 行，滑块 {start}-{end}/{bottom}')
                # Retain the field fast path. A miss scans from the top, regardless of catalog order.
                if mode == FIELD and not hinted and name in NAMES[FIELD]:
                    hinted = True
                    goal = top + (bottom-top) * (NAMES[FIELD].index(name)+.5) / len(NAMES[FIELD])
                    shift = round(goal - (start+end)/2)
                    if abs(shift) > 5 and not (shift < 0 and start <= top+4):
                        y = np.clip((end if shift > 0 else start) + shift, top+2, bottom-2)
                        task.click(round(x*scale), round(float(y)*scale), move=True, after_sleep=.4)
                        continue
                if start <= top + 4:
                    reset = True
                if reset and end >= bottom - 4:
                    if not stalled:
                        task.sleep(.35)
                        continue
                    break
                if stalled % 2 == 0 and (not reset or not fine_scroll or stalled):
                    # Click beyond the leading edge. Half a visible page keeps rows
                    # overlapping even with different viewport heights and group headers.
                    y = min(bottom-2, end + round(size * .5)) if reset else top+2
                    task.click(round(x*scale), round(y*scale), move=True, after_sleep=.5)
                    continue
            # A wheel event alone can stay on the left tabs in a background window.
            # Move onto the list first, and confirm the result on the next frame.
            task.move_relative(.55, .58)
            task.sleep(.1)
            delta = (-1 if fine_scroll else -2) if reset else 32
            task.log_info(f'{LABELS[mode]}切换滚轮翻页，方向 {delta}，连续未移动 {stalled} 次')
            task.scroll(.55, .58, delta)
            task.sleep(.6)
            if not thumb:
                reset = True
        raise RuntimeError(f'未在列表中同时匹配「{name}」的头像与标题，已停止，不按位置猜测')


def import_rows(path):
    frame = cv2.imdecode(np.frombuffer(Path(path).read_bytes(),np.uint8), 1)
    if frame is None:
        raise ValueError('图片无法打开')
    h,w = frame.shape[:2]
    if (w,h) == (2307,1341):
        frame = frame[44:1340,2:2306]
    elif 0 <= h-round(w*9/16) <= 80:
        frame = frame[h-round(w*9/16):]
    else:
        raise ValueError('请选择 16:9 游戏窗口完整截图')
    image = normal(frame)
    template, = _templates((Labels.boss_proceed.value,))
    values = cv2.matchTemplate(image[225:935,1798:1853],template,cv2.TM_CCOEFF_NORMED)
    ys,_ = np.where((values > .80) & (values == cv2.dilate(values,np.ones((25,25),np.uint8))))
    return [image[y-56:y+56,750:1198].copy() for y in (ys + 225 + template.shape[0] // 2) if 265 <= y <= 905]


def add_entry(mode, name, sample):
    import re
    if not re.fullmatch(r'[\u3400-\u9fffA-Za-z0-9·（）() -]{1,32}', name):
        raise ValueError('请输入 1 到 32 个字的目标名称')
    entries = catalog(mode)
    for label, old in entries.values():
        if label == name or (score(old[7:105,7:105],sample[15:97,15:97]) >= .86
                             and score(old[:40,135:363], sample[2:38,135:363]) >= .8):
            raise ValueError(f'已存在「{label}」，请直接从下拉菜单选择')
    key = max(999, max(entries))+1
    prefix = 'weekly' if mode == WEEKLY else 'field'
    CUSTOM.mkdir(parents=True, exist_ok=True)
    path = CUSTOM / f'{prefix}_{key}_{name}.png'
    sample = sample.copy()
    sample[40:, 112:] = 0
    sample[:, 365:] = 0
    encoded = cv2.imencode('.png', sample)[1].tobytes()
    with path.open('xb') as f:
        f.write(encoded)
    return key


def portrait_icon(row, label):
    """Remove the F2 card background from the UI copy only."""
    face = row[:, :112]
    # The two opposite corners include a white rim. Clip by shape, not by
    # brightness, to preserve light hair and highlights inside the portrait.
    y, x = np.ogrid[:112, :112]
    corner = np.maximum(28 - x, 0)**2 + np.maximum(28 - y, 0)**2 > 26**2
    # Remove flat slate areas, ignoring small patches of similar armour.
    slate = cv2.inRange(face, (66, 55, 44), (75, 63, 52))
    _, labels, stats, _ = cv2.connectedComponentsWithStats(slate)
    background = (labels != 0) & (stats[labels, cv2.CC_STAT_AREA] >= 24)
    alpha = np.where(background | corner | corner[::-1, ::-1], 0, 255).astype(np.uint8)
    if label == '无归的谬误':
        # The cyan flare fades into the card on either side of the helmet.
        sides = (np.abs(x - 55.5) > 29) & (y < 70)
        glow = np.clip((face[:, :, 0].astype(np.int16) - 76) * 2, 0, 255)
        alpha[sides] = np.minimum(alpha, glow)[sides]
    icon = cv2.cvtColor(face, cv2.COLOR_BGR2BGRA)
    icon[:, :, 3] = cv2.GaussianBlur(alpha, (5, 5), 0.65)
    return icon


def install_ui(task):
    from PySide6.QtCore import QSignalBlocker, QSize
    from PySide6.QtGui import QPixmap, QIcon
    from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QDialog, QFileDialog,
                                   QDialogButtonBox, QLineEdit, QLabel, QMessageBox, QSpinBox)
    from src.gui.TargetEditor import install_editor
    from ok.ui.qt.tasks.config_editors import ConfigEditor
    from ok.ui.qt.kit.inputs import ComboBox
    from ok.ui.qt.kit.buttons import Button

    def icon(image):
        pixmap = QPixmap()
        pixmap.loadFromData(cv2.imencode('.png',image)[1].tobytes())
        return QIcon(pixmap)

    class Picker(ConfigEditor):
        def __init__(self, config, key, mode):
            holder = QWidget()
            layout = QHBoxLayout(holder)
            layout.setContentsMargins(0,0,0,0)
            layout.setSpacing(6)
            combo = ComboBox()
            combo.setIconSize(QSize(30,30))
            combo.view().setIconSize(QSize(32,32))
            combo.setMinimumHeight(40)
            combo.setMaxVisibleItems(9)
            combo.setMinimumWidth(0)
            combo.setSizeAdjustPolicy(ComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            layout.addWidget(combo, 1)
            self.number = QSpinBox()
            self.number.setRange(1, 99999999)
            layout.addWidget(self.number)
            add = Button('补录', size='small')
            add.setToolTip('从 F2 完整截图补录新 Boss')
            layout.addWidget(add)
            super().__init__({},config,key,holder,control_width=324)
            self.title_label.setText(LABELS[mode]+'目标')
            self.mode = mode
            self.combo = combo
            self.reload()
            self.number.valueChanged.connect(self.update_config)
            combo.currentIndexChanged.connect(self.change)
            add.clicked.connect(self.import_one)

        def on_form_ready(self, form):
            if self.mode == WEEKLY:
                bind(form)

        def reload(self):
            with QSignalBlocker(self.combo):
                self.combo.clear()
                self.combo.addItem('按序号 / By number', 0)
                for code,(label,image) in catalog(self.mode).items():
                    self.combo.addItem(icon(portrait_icon(image, label)), label, code)
            self.update_value()

        def update_value(self):
            with QSignalBlocker(self.combo):
                self.combo.setPlaceholderText('请选择目标')
                code = self.config.get(IDS[self.mode], 0)
                self.combo.setCurrentIndex(self.combo.findData(code))
                self.number.setVisible(not code)
                with QSignalBlocker(self.number):
                    self.number.setValue(self.config.get(self.key, 1))

        def change(self,index):
            if index >= 0:
                code = self.combo.itemData(index)
                self.config[IDS[self.mode]] = code
                self.number.setVisible(not code)
                self.value_changed.emit(self.config.get(self.key, 1))

        def import_one(self):
            path,_ = QFileDialog.getOpenFileName(self, '选择'+LABELS[self.mode]+'完整截图', '',
                                                 '截图 (*.png *.jpg *.jpeg)')
            if not path:
                return
            try:
                samples = import_rows(path)
                if not samples:
                    raise ValueError('没有识别到完整的挑战行，请检查截图')
                dialog = QDialog(self)
                dialog.setWindowTitle('补录 · '+LABELS[self.mode])
                layout = QVBoxLayout(dialog)
                layout.addWidget(QLabel('选择新目标，输入图中名称。保存后自动选中。'))
                rows = ComboBox()
                rows.setIconSize(QSize(336,84))
                rows.view().setIconSize(QSize(336,84))
                rows.setMinimumSize(396,96)
                for sample in samples:
                    rows.addItem(icon(sample),'')
                layout.addWidget(rows)
                edit = QLineEdit()
                edit.setMaxLength(32)
                edit.setPlaceholderText('输入 Boss 名称')
                layout.addWidget(edit)
                buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
                buttons.accepted.connect(dialog.accept)
                buttons.rejected.connect(dialog.reject)
                layout.addWidget(buttons)
                if not dialog.exec():
                    return
                key = add_entry(self.mode,edit.text().strip(),samples[rows.currentIndex()])
                self.reload()
                self.combo.setCurrentIndex(self.combo.findData(key))
            except Exception as exc:
                QMessageBox.warning(self,'补录失败',str(exc))

    def bind(form):
        widgets = form.config_widget_by_key
        manual = widgets.get('Boss')
        if not manual or not hasattr(manual,'combo_box'):
            return
        original_title = manual.title_label.text()
        original_desc = manual.description_label.text()
        def refresh(*_):
            try:
                value = profile(form.config)
            except RuntimeError:
                value = None
            manual.combo_box.setEnabled(value is None)
            manual.title_label.setText('战斗配置（自动）' if value else original_title)
            manual.description_label.setText('随传送目标切换' if value else original_desc)
            if value and value in manual.options:
                with QSignalBlocker(manual.combo_box):
                    manual.combo_box.setCurrentIndex(manual.options.index(value))
            else:
                manual.update_value()
        for key in ['Teleport to Boss',*KEYS.values()]:
            if key in widgets:
                widgets[key].value_changed.connect(refresh)
        refresh()

    def make(form, key, value):
        mode = WEEKLY if key == KEYS[WEEKLY] else FIELD
        return Picker(form.config, key, mode)

    for mode, key in KEYS.items():
        install_editor(task, key, LABELS[mode] + ' · 头像或序号', make, (key, IDS[mode]))
