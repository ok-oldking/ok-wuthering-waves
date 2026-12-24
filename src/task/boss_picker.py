"""F2 portrait catalog and verified row lookup for the Simplified Chinese client."""
from functools import lru_cache, wraps
from pathlib import Path

import cv2
import numpy as np
from ok import Config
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
DISPLAY = {'虚妄诞生之种': '达妮娅 · 虚妄诞生之种'}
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


def normal(frame):
    if frame is None or abs(frame.shape[1]/frame.shape[0] - 16/9) > .02:
        raise RuntimeError('需要 16:9 游戏画面，未执行点击')
    return cv2.resize(frame[:, :, :3], (1920,1080))


def score(zone, template):
    return float(cv2.matchTemplate(zone, template, cv2.TM_CCOEFF_NORMED).max())


def matches(image, y, sample):
    # Exclude hover borders, section headers and the weekly suffix shared by every entry.
    if y < 264 or y > 916:
        return False
    face = score(image[y-48:y+48,757:855], sample[15:97,15:97])
    if face < .80:
        return False
    # 朔雷之鳞 and 云闪之鳞 share a similar portrait and suffix.
    prefix = score(image[y-62:y-11,878:955], sample[2:38,139:189])
    title = score(image[y-62:y-11,878:1125], sample[2:38,135:363])
    return prefix >= .73 and title >= .77


def center(button, frame):
    return round((button.y + button.height/2) * 1080 / frame.shape[0])


class BossRows:
    @staticmethod
    def locate(task, frame, sample, mode=None):
        image = normal(frame)
        if mode == FIELD:
            # At the bottom the last button can extend past the normal
            # book search area. Include it without relaxing the score.
            box = task.box_of_screen(.9113, .217, .9613, .881)
            rows = task.find_feature('boss_proceed', box=box, threshold=.8, frame=frame)
        else:
            rows = task._book_proceed_buttons(frame)
        found = [b for b in rows if matches(image, center(b,frame), sample)]
        if len(found) > 1:
            raise RuntimeError('同名同头像目标不唯一，停止传送')
        return image, rows, found[0] if found else None

    @staticmethod
    def field_pages(name, size):
        # 1080p book track. The catalog position is a hint only. If a new
        # or reordered boss misses, scan overlapping pages from the top.
        names = NAMES[FIELD]
        if name in names:
            yield 214 + 736 * (names.index(name) + .5) / len(names)
        start, end = 214 + size / 2, 950 - size / 2
        yield from np.linspace(start, end, 1 + int(np.ceil((end-start) / (size * .60))))

    @staticmethod
    def field_thumb(image):
        track = image[214:951, 1867:1871].min(axis=2).mean(axis=1)
        bright = np.flatnonzero(track > 165)
        if 70 <= len(bright) <= 190 and bright[-1] - bright[0] < len(bright) + 5:
            return int(bright[0]) + 214, int(bright[-1]) + 214

    @classmethod
    def select(cls, task, mode, name, sample):
        task.sleep(.2 if mode == FIELD else .5)
        previous = None
        reset = False
        stalled = 0
        pages = None
        for step in range(60):
            frame = task.frame
            image, rows, hit = cls.locate(task, frame, sample, mode)
            if hit is not None:
                # Recheck on a fresh frame to avoid clicking while the book is moving.
                again = task.next_frame()
                _, _, checked = cls.locate(task, again, sample, mode)
                if (checked is not None and frame.shape == again.shape
                        and abs(checked.y - hit.y) <= 3):
                    return checked
                task.sleep(.4)
                continue
            if not rows:
                if mode == FIELD and not stalled:
                    stalled = 1
                    task.sleep(.3)
                    continue
                raise RuntimeError('没有识别到 F2 挑战按钮，已停止')
            if mode == FIELD:
                thumb = cls.field_thumb(image)
                if thumb:
                    stalled = 0
                    start, end = thumb
                    if pages is None:
                        pages = cls.field_pages(name, end - start + 1)
                    mid = (start + end) / 2
                    goal = next((p for p in pages if abs(p - mid) > 5), None)
                    if goal is None:
                        break
                    # The game aligns the near edge of the thumb to a track
                    # click, not its center. Offset in the direction of travel.
                    edge = end if goal > mid else start
                    y = np.clip(round(edge + goal - mid) + (2 if goal > mid else -2), 216, 950)
                    task.click_relative(.973, float(y) / 1080, move=True, after_sleep=.35)
                    continue
            top = 272 if mode == WEEKLY else 214
            bar = image[top+4:top+15,1866:1871].min(axis=2)
            if not reset and (bar > 165).mean() < .42:
                if mode == FIELD:
                    task.move_relative(.55, .58)
                task.scroll(.55, .58, 32)
                task.sleep(1)
                reset = True
                continue
            reset = True
            strip = image[281:916:4,760:855:3]
            if previous is not None and cv2.absdiff(strip,previous).mean() < 2:
                stalled += 1
                if stalled >= 2:
                    break
            else:
                stalled = 0
            previous = strip.copy()
            if mode == FIELD:
                task.move_relative(.55, .58)
                task.scroll(.55, .58, -4)
                task.sleep(.4)
            else:
                task.scroll(.55, .58, -1)
                task.sleep(.7)
        raise RuntimeError(f'没有同时匹配「{name}」的头像与标题，已停止，不按位置猜测')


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


def install_ui(task_type):
    from PySide6.QtCore import QSignalBlocker, QSize
    from PySide6.QtGui import QPixmap, QIcon
    from PySide6.QtWidgets import (QWidget, QHBoxLayout, QVBoxLayout, QDialog, QFileDialog,
                                   QDialogButtonBox, QLineEdit, QLabel, QMessageBox, QSpinBox)
    from ok.ui.qt.tasks.config_form import ConfigForm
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

        def reload(self):
            with QSignalBlocker(self.combo):
                self.combo.clear()
                self.combo.addItem('按序号 / By number', 0)
                for code,(label,image) in catalog(self.mode).items():
                    self.combo.addItem(icon(portrait_icon(image, label)), DISPLAY.get(label,label), code)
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

    create = ConfigForm._create_config_widget
    init = ConfigForm.__init__
    if getattr(create,'_boss_portraits',False):
        return

    def show_picker(form):
        return isinstance(form.task, task_type) and (
            any(form.config.get(key, 0) for key in IDS.values()) or form.task.game_lang == 'zh_CN')

    def make(form, key, value):
        if show_picker(form):
            for mode,field in KEYS.items():
                if key == field:
                    return Picker(form.config, key, mode)
        return create(form,key,value)

    @wraps(init)
    def bind(form,*args,**kwargs):
        init(form,*args,**kwargs)
        if not show_picker(form):
            return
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

    make._boss_portraits = True
    ConfigForm._create_config_widget = make
    ConfigForm.__init__ = bind
