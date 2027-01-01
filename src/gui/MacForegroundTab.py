"""Start the guarded Mac commands from the packaged app, one at a time and each in its own process."""
import json
import os
from pathlib import Path
import signal
import sys

from PySide6.QtCore import QCoreApplication, QProcess, QTimer
from PySide6.QtWidgets import QHBoxLayout, QPlainTextEdit, QVBoxLayout, QWidget

from ok import Config, og
from ok.core.icons import Icon
from ok.ui.qt.kit.buttons import Button
from ok.ui.qt.kit.labels import Label
from ok.ui.qt.widget.CustomTab import CustomTab

# macos_entry.check_console refuses to start within 5 seconds of user input.
IDLE_SECONDS = 6
ACTIONS = ('enter', 'status', 'daily')
FARM, CULTIVATION = 'Which to Farm', 'Cultivation Target'

TEXT = {
    'name': ('Mac 前台', 'Mac Foreground'),
    'about': (
        '实验性功能，仅支持国际服客户端、简体中文、Asia 服，主显示器 1920×1080 全屏且已登录。China 和 Global '
        '只是下载与更新线路，不代表支持的服务器。\n点击后请切换到游戏，并停止使用键盘和鼠标。停止操作 6 秒后开始，'
        '运行期间游戏须保持在前台，切走即停止。',
        'Experimental. Supports only the global client in Simplified Chinese on the Asia server, full screen on a '
        '1920×1080 main display and already signed in. China and Global are download and update routes, not game '
        'servers.\nAfter clicking, switch to the game and leave the keyboard and mouse alone. The command starts after '
        '6 idle seconds. Keep the game in front: switching away stops it.'),
    'run': ('运行', 'Run'),
    'enter': ('进入游戏', 'Enter game'),
    'status': ('读取日常状态', 'Read daily status'),
    'daily': ('日常一条龙（消耗自然波片）', 'Daily Task (spends natural Waveplates)'),
    'stop': ('停止', 'Stop'),
    'ready': ('未运行', 'Not running'),
    'waiting': ('等待停止操作，随后开始：', 'Waiting for the keyboard and mouse to be idle, then starting: '),
    'running': ('正在运行：', 'Running: '),
    'stopping': ('正在停止', 'Stopping'),
    'done': ('已完成：', 'Finished: '),
    'failed': ('未完成，请查看下方输出并检查游戏：', 'Not completed. Read the output below and check the game: '),
    'cancelled': ('已取消', 'Cancelled'),
    'permissions': ('系统权限', 'System permissions'),
    'screen-recording': ('屏幕录制', 'Screen Recording'),
    'accessibility': ('辅助功能', 'Accessibility'),
    'granted': ('已授权', 'granted'),
    'missing': ('未授权', 'not granted'),
    'request': ('请求权限', 'Request permissions'),
    'restart': ('授权由你在系统设置中完成。授权后请重新启动本应用，更新后可能需要重新授权。',
                'Grant access yourself in System Settings, then restart this app. Updates may need a new grant.'),
    'profile': ('日常配置', 'Daily Task setup'),
    'profile_set': ('体力用途：培养目标', 'Waveplates: Cultivation Target'),
    'profile_unset': ('Mac 日常只支持培养目标，当前未选择。', 'The Mac Daily Task needs Cultivation Target, which is not selected.'),
    'use_cultivation': ('改用培养目标', 'Use Cultivation Target'),
    'output': ('输出', 'Output'),
}


def text(key):
    chinese = og.app is None or og.app.locale.name().startswith('zh')
    return TEXT[key][0 if chinese else 1]


def daily_config():
    return Path(Config.config_folder) / 'DailyTask.json'


def cultivation_selected():
    try:
        return json.loads(daily_config().read_text(encoding='utf-8')).get(FARM) == CULTIVATION
    except FileNotFoundError:
        return False


def select_cultivation():
    """The file DailyTask reads. It fills in every other option itself."""
    path = daily_config()
    data = json.loads(path.read_text(encoding='utf-8')) if path.is_file() else {}
    data[FARM] = CULTIVATION
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=4), encoding='utf-8')


def idle_seconds():
    import Quartz
    return Quartz.CGEventSourceSecondsSinceLastEventType(0, Quartz.kCGAnyInputEventType)


class MacForegroundTab(CustomTab):
    icon = Icon.GAME

    def __init__(self):
        super().__init__()
        from ok.device.services.permissions import create_permission_service

        self.permissions = create_permission_service()
        self.pending = self.process = None
        self.stopping = False
        about = Label(text('about'))
        about.setWordWrap(True)
        self.add_widget(about)

        self.buttons = {}
        row = QHBoxLayout()
        for action in ACTIONS:
            self.buttons[action] = Button(text(action))
            self.buttons[action].clicked.connect(lambda _=False, a=action: self.request(a))
            row.addWidget(self.buttons[action])
        self.stop_button = Button(text('stop'))
        self.stop_button.clicked.connect(lambda: self.stop())
        row.addWidget(self.stop_button)
        row.addStretch(1)
        self.status = Label(text('ready'))
        self.status.setWordWrap(True)
        self.card('run', row, self.status)

        self.permission_label = Label('')
        self.permission_button = Button(text('request'))
        self.permission_button.clicked.connect(self.request_permissions)
        hint = Label(text('restart'), 'caption')
        hint.setWordWrap(True)
        self.card('permissions', self.line(self.permission_label, self.permission_button), hint)

        self.profile_label = Label('')
        self.profile_button = Button(text('use_cultivation'))
        self.profile_button.clicked.connect(self.use_cultivation)
        self.card('profile', self.line(self.profile_label, self.profile_button))

        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        self.output.setMaximumBlockCount(2000)
        self.output.setMinimumHeight(180)
        self.card('output', self.output)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        self.timer.start(1000)
        QCoreApplication.instance().aboutToQuit.connect(self.shutdown)
        self.refresh()

    @property
    def name(self):
        return text('name')

    def line(self, *widgets):
        row = QHBoxLayout()
        for widget in widgets:
            row.addWidget(widget)
        row.addStretch(1)
        return row

    def card(self, title, *items):
        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setContentsMargins(0, 0, 0, 0)
        for item in items:
            layout.addLayout(item) if isinstance(item, QHBoxLayout) else layout.addWidget(item)
        self.add_card(text(title), box)

    def showEvent(self, event):
        super().showEvent(event)
        # The run bar starts tasks without the foreground checks, and this window has no tasks for it.
        bar = getattr(self.window(), 'run_bar', None)
        if bar is not None:
            bar.hide()

    def refresh(self):
        idle = self.pending is None and self.process is None
        for button in self.buttons.values():
            button.setEnabled(idle)
        self.stop_button.setEnabled(not idle and not self.stopping)
        states = self.permissions.snapshot()
        self.permission_label.setText('　'.join(
            f"{text(s.kind.value)}: {text('granted' if s.granted else 'missing')}" for s in states))
        self.permission_button.setVisible(not all(s.granted for s in states))
        selected = cultivation_selected()
        self.profile_label.setText(text('profile_set' if selected else 'profile_unset'))
        self.profile_button.setVisible(not selected)
        self.profile_button.setEnabled(idle)

    def request_permissions(self):
        """Only asks macOS to show its own prompts. The user decides in System Settings."""
        for status in self.permissions.snapshot():
            if not status.granted:
                self.permissions.request(status.kind)
        self.refresh()

    def use_cultivation(self):
        select_cultivation()
        self.refresh()

    def request(self, action):
        if self.pending is None and self.process is None:
            self.pending = action
            self.output.clear()
            self.status.setText(text('waiting') + text(action))
            self.refresh()

    def tick(self):
        if self.pending is not None and idle_seconds() > IDLE_SECONDS:
            action, self.pending = self.pending, None
            self.launch(action)
        elif self.isVisible():
            self.refresh()

    def launch(self, action):
        self.stopping = False
        self.process = QProcess(self)
        self.process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        self.process.setWorkingDirectory(os.getcwd())
        self.process.readyReadStandardOutput.connect(self.read)
        self.process.finished.connect(lambda code, state, a=action: self.finished(a, code, state))
        self.process.errorOccurred.connect(lambda error, a=action: self.start_failed(a, error))
        self.status.setText(text('running') + text(action))
        self.process.start(sys.executable, [str(Path('main.py').resolve()), action])
        self.refresh()

    def read(self):
        data = bytes(self.process.readAllStandardOutput()).decode('utf-8', 'replace').rstrip()
        if data:
            self.output.appendPlainText(data)

    def start_failed(self, action, error):
        if error == QProcess.ProcessError.FailedToStart:
            self.output.appendPlainText(self.process.errorString())
            self.finished(action, 1, QProcess.ExitStatus.CrashExit)

    def finished(self, action, code, state):
        self.read()
        ok = code == 0 and state == QProcess.ExitStatus.NormalExit
        self.status.setText(text('cancelled') if self.stopping else text('done' if ok else 'failed') + text(action))
        self.process.deleteLater()
        self.process, self.stopping = None, False
        self.refresh()

    def stop(self):
        if self.pending is not None:
            self.pending = None
            self.status.setText(text('cancelled'))
        elif self.process is not None and not self.stopping:
            # An interrupt lets the command release held keys and buttons. Never kill it.
            self.stopping = True
            self.status.setText(text('stopping'))
            if self.process.processId():
                os.kill(self.process.processId(), signal.SIGINT)
        self.refresh()

    def shutdown(self):
        """Quitting or updating the app must not leave a command running."""
        self.timer.stop()
        self.stop()
        if self.process is not None:
            self.process.waitForFinished(15000)
