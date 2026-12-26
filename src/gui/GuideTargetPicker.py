"""Qt-only controls for the Simplified Chinese F2 catalog."""
from functools import wraps

import cv2

from src.task.guide_targets import (DAILY_PICKER, FARM, LABELS, NAMES, NEST, NIGHT, TACET,
                                    TARGETS, catalog, label)


def install_ui():
    from src.task.DailyTask import ADDITIONAL_TASKS, DailyTask
    from src.task.NightmareNestTask import NightmareNestTask
    from src.task.TacetTask import TacetTask
    from PySide6.QtCore import QSize, Qt, QSignalBlocker
    from PySide6.QtGui import QIcon, QPixmap
    from PySide6.QtWidgets import (QDialog, QHBoxLayout, QVBoxLayout, QLabel, QTabWidget,
                                   QWidget, QListWidget, QListWidgetItem, QMessageBox, QAbstractItemView)
    from ok.ui.qt.kit.buttons import Button
    from ok.ui.qt.kit.inputs import ComboBox
    from ok.ui.qt.tasks.config_form import ConfigForm
    from ok.ui.qt.tasks.config_editors import ConfigEditor

    # ok-script 3.0.34 has no custom config editor factory. Delegate all unrelated rows.
    create = ConfigForm._create_config_widget
    original_init = ConfigForm.__init__
    if getattr(create, '_guide_picker', False):
        return

    def icon(group, number):
        pixmap = QPixmap()
        pixmap.loadFromData(cv2.imencode('.png', catalog(group)[number-1][0])[1].tobytes())
        return QIcon(pixmap)

    class TacetPicker(ConfigEditor):
        def __init__(self, form):
            combo = ComboBox()
            combo.setMinimumHeight(42)
            combo.setMaxVisibleItems(9)
            combo.setIconSize(QSize(32, 32))
            combo.view().setIconSize(QSize(34, 34))
            combo.setSizeAdjustPolicy(ComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
            for number in range(1, len(NAMES[TACET])+1):
                combo.addItem(icon(TACET, number), label(TACET, number), number)
            super().__init__(form.config_description, form.config, TACET, combo, control_width=322)
            self.title_label.setText('无音区目标')
            self.combo = combo
            self.update_value()
            combo.currentIndexChanged.connect(self.change)

        def change(self, index):
            if index >= 0:
                self.update_config(self.combo.itemData(index))

        def update_value(self):
            with QSignalBlocker(self.combo):
                number = self.config.get(self.key)
                self.combo.setPlaceholderText(f'原序号 {number} · 请核对目标')
                self.combo.setCurrentIndex(self.combo.findData(number))

    class Selection(QDialog):
        def __init__(self, editor):
            super().__init__(editor)
            self.setWindowTitle(editor.title_label.text())
            self.resize(480, 546)
            self.lists = {}
            self.selected = editor.selected()
            box = QVBoxLayout(self)
            box.setContentsMargins(18, 16, 18, 16)
            box.setSpacing(10)
            hint = QLabel('按 F2 原序号选择。未开放的聚落仅本轮跳过，下次会重新检查。')
            hint.setWordWrap(True)
            box.addWidget(hint)
            self.tabs = QTabWidget()
            box.addWidget(self.tabs, 1)
            for group, chosen in self.selected.items():
                page = QWidget()
                layout = QVBoxLayout(page)
                actions = QHBoxLayout()
                layout.addLayout(actions)
                counter = QLabel()
                actions.addWidget(counter, 1)
                listing = QListWidget()
                self.lists[group] = listing
                listing.setIconSize(QSize(38, 38))
                listing.setVerticalScrollMode(QAbstractItemView.ScrollPerPixel)
                listing.setSelectionMode(QAbstractItemView.NoSelection)
                listing.setAlternatingRowColors(True)
                listing.setSpacing(1)
                for number in range(1, len(NAMES[group]) + 1):
                    item = QListWidgetItem(icon(group, number), label(group, number), listing)
                    item.setSizeHint(QSize(0, 48))
                    item.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
                    item.setCheckState(Qt.Checked if number in chosen else Qt.Unchecked)
                layout.addWidget(listing)
                for title, checked in [('全选', True), ('清空', False)]:
                    button = Button(title, size='small')
                    button.clicked.connect(lambda _, g=group, c=checked: self.toggle_all(g, c))
                    actions.addWidget(button)
                self.tabs.addTab(page, LABELS[group])
                listing.itemChanged.connect(lambda item, g=group: self.change(g, item))
                listing.counter = counter
                self.refresh(group)
            footer = QHBoxLayout()
            footer.addStretch(1)
            cancel = Button('取消')
            cancel.clicked.connect(self.reject)
            save = Button('保存选择', variant='primary')
            save.clicked.connect(self.confirm)
            footer.addWidget(cancel)
            footer.addWidget(save)
            box.addLayout(footer)

        def refresh(self, group):
            listing = self.lists[group]
            chosen = self.selected[group]
            listing.counter.setText(f'已选 {len(chosen)} / {listing.count()}')

        def toggle_all(self, group, checked):
            listing = self.lists[group]
            with QSignalBlocker(listing):
                for i in range(listing.count()):
                    listing.item(i).setCheckState(Qt.Checked if checked else Qt.Unchecked)
            self.selected[group] = list(range(1, listing.count()+1)) if checked else []
            self.refresh(group)

        def change(self, group, item):
            number = self.lists[group].row(item)+1
            chosen = self.selected[group]
            if item.checkState() == Qt.Checked:
                if number not in chosen:
                    chosen.append(number)
            elif number in chosen:
                chosen.remove(number)
            self.refresh(group)

        def confirm(self):
            if not any(self.selected.values()):
                QMessageBox.warning(self, '未选择目标', '请至少选择一个目标。')
                return
            self.accept()

    class Picker(ConfigEditor):
        def __init__(self, config):
            button = Button()
            button.setMaximumWidth(316)
            super().__init__({}, config, FARM, button, control_width=316)
            self.title_label.setText('聚落目标')
            self.description_label.setText('每日与独立任务共用，简中 16:9')
            self.description_label.show()
            self.button = button
            self.update_value()
            button.clicked.connect(self.edit)

        def selected(self):
            data = self.config.get(TARGETS, {})
            categories = self.config.get(FARM) or []
            result = {}
            for group in (NEST, NIGHT):
                numbers = range(1, len(NAMES[group]) + 1)
                selected = data.get(group, numbers)
                result[group] = [i for i in numbers if i in selected] if group in categories else []
            return result

        def showEvent(self, event):
            self.update_value()
            super().showEvent(event)

        def update_value(self):
            choices = self.selected()
            rows = [(g, n) for g, selected in choices.items() for n in selected]
            self.button.setToolTip('\n'.join(LABELS[g] + '  ' + label(g, n) for g, n in rows))
            self.button.set_icon(icon(*rows[0]) if rows else None)
            if not rows:
                title = '选择目标'
            elif len(rows) == 1:
                title = label(*rows[0])
            else:
                title = '   /   '.join(f'{LABELS[g]} {len(v)}/{len(NAMES[g])}' for g, v in choices.items())
            self.button.setText(title)

        def edit(self):
            dialog = Selection(self)
            try:
                if dialog.exec():
                    self.apply(dialog.selected)
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, '保存失败', str(exc))
            finally:
                dialog.deleteLater()

        def apply(self, choices):
            self.config[TARGETS] = {g: sorted(v) for g, v in choices.items() if 0 < len(v) < len(NAMES[g])}
            self.update_config([g for g in (NIGHT, NEST) if choices[g]])
            self.update_value()

    @wraps(original_init)
    def bind(form, task, config, default_config, config_description, config_type, parent=None):
        # A per-account form edits a separate config. Never expose the global nest picker there.
        if (isinstance(task, DailyTask) and config is task.config and ADDITIONAL_TASKS in (config_type or {})
                and task.get_task_by_class(NightmareNestTask) is not None):
            config_type = dict(config_type)
            config_type[DAILY_PICKER] = {'type': 'button'}
        original_init(form, task, config, default_config, config_description, config_type, parent)

    def make(form, key, value):
        if key == TACET and isinstance(form.task, (DailyTask, TacetTask)):
            return TacetPicker(form)
        if key == FARM and isinstance(form.task, NightmareNestTask):
            return Picker(form.config)
        if key == DAILY_PICKER and isinstance(form.task, DailyTask):
            return Picker(form.task.get_task_by_class(NightmareNestTask).config)
        return create(form, key, value)

    make._guide_picker = True
    ConfigForm._create_config_widget = make
    ConfigForm.__init__ = bind
