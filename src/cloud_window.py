"""Fit the native cloud browser window to its configured video viewport on Windows."""

import threading
from functools import lru_cache

from ok import Logger, og

logger = Logger.get_logger(__name__)
MAX_MEASUREMENT_FAILURES = 3


class InvalidWindowMeasurement(Exception):
    """The window geometry is temporarily unavailable or inconsistent."""


@lru_cache(maxsize=32)
def warn_window_too_large(viewport, monitor_rect):
    logger.warning(f'Cloud viewport {viewport} cannot fit on monitor {monitor_rect}; select a smaller cloud resolution')


def window_adjustment(window_rect, client_origin, client_size, renderer_origin, viewport, monitor_rect):
    """Return a window position and size using measured client and toolbar dimensions."""
    left, top, right, bottom = window_rect
    cx, cy = client_origin
    cw, ch = client_size
    rx, ry = renderer_origin
    vw, vh = viewport
    ml, mt, mr, mb = monitor_rect
    if (min(cw, ch, vw, vh, right - left, bottom - top, mr - ml, mb - mt) <= 0
            or rx < cx or ry < cy):
        raise InvalidWindowMeasurement('Invalid window, client, renderer or monitor geometry')
    missing_w = max(0, rx - cx + vw - cw)
    missing_h = max(0, ry - cy + vh - ch)
    if not missing_w and not missing_h:
        return None
    width, height = right - left + missing_w, bottom - top + missing_h
    if width <= 0 or height <= 0:
        return None
    if vw > mr - ml or vh > mb - mt:
        warn_window_too_large(tuple(viewport), tuple(monitor_rect))
        return None
    # Keep the outer window on screen when possible. Otherwise keep the
    # renderer on screen and let the browser chrome extend beyond the edge.
    if width <= mr - ml:
        min_x, max_x = ml, mr - width
    else:
        min_x, max_x = ml - (rx - left), mr - (rx - left) - vw
    if height <= mb - mt:
        min_y, max_y = mt, mb - height
    else:
        min_y, max_y = mt - (ry - top), mb - (ry - top) - vh
    x = max(min_x, min(left, max_x))
    y = max(min_y, min(top, max_y))
    return x, y, width, height


def find_cloud_window(capture):
    """Find the capture window, requiring an unambiguous fallback."""
    import win32con
    import win32gui
    import win32process

    browser = getattr(capture, 'browser', None)
    process = getattr(browser, '_process', None)
    if not process or process.poll() is not None or not capture.connected():
        return None

    def is_owned_window(hwnd):
        return (hwnd and win32gui.IsWindow(hwnd) and win32gui.IsWindowVisible(hwnd)
                and win32gui.GetClassName(hwnd) == 'Chrome_WidgetWin_1'
                and win32process.GetWindowThreadProcessId(hwnd)[1] == process.pid)

    def renderer_for(hwnd):
        if win32gui.IsIconic(hwnd) or win32gui.GetWindowPlacement(hwnd)[1] == win32con.SW_SHOWMAXIMIZED:
            return None
        renderers = []

        def collect_renderer(child, _):
            if win32gui.IsWindowVisible(child) and win32gui.GetClassName(child) == 'Chrome_RenderWidgetHostHWND':
                _, _, width, height = win32gui.GetClientRect(child)
                if width > 0 and height > 0:
                    renderers.append((width * height, win32gui.ClientToScreen(child, (0, 0))))

        win32gui.EnumChildWindows(hwnd, collect_renderer, None)
        if renderers:
            return hwnd, max(renderers, key=lambda item: item[0])[1]
        return None

    capture_hwnd = getattr(capture, 'hwnd', 0)
    if is_owned_window(capture_hwnd):
        return renderer_for(capture_hwnd)

    windows = []

    def collect_window(hwnd, _):
        if is_owned_window(hwnd):
            windows.append(hwnd)

    win32gui.EnumWindows(collect_window, None)
    candidates = [candidate for hwnd in windows if (candidate := renderer_for(hwnd))]
    return candidates[0] if len(candidates) == 1 else None


def measure_cloud_window(capture, window):
    import pywintypes
    import win32api
    import win32con
    import win32gui

    hwnd, renderer_origin = window
    try:
        _, _, cw, ch = win32gui.GetClientRect(hwnd)
        monitor = win32api.GetMonitorInfo(win32api.MonitorFromWindow(hwnd, win32con.MONITOR_DEFAULTTONEAREST))
        return window_adjustment(win32gui.GetWindowRect(hwnd), win32gui.ClientToScreen(hwnd, (0, 0)),
                                 (cw, ch), renderer_origin, capture.config['resolution'], monitor['Monitor'])
    except (OSError, pywintypes.error) as error:
        raise InvalidWindowMeasurement('Could not read window geometry') from error


def adjust_cloud_window(capture, window=None):
    """Resize a measured window once."""
    import win32con
    import win32gui
    import win32process

    window = window or find_cloud_window(capture)
    if not window:
        return False
    hwnd, _ = window
    process = getattr(getattr(capture, 'browser', None), '_process', None)
    if (not process or process.poll() is not None or not win32gui.IsWindow(hwnd)
            or win32process.GetWindowThreadProcessId(hwnd)[1] != process.pid):
        raise InvalidWindowMeasurement('Cloud window is no longer owned by the browser')
    adjustment = measure_cloud_window(capture, window)
    if not adjustment:
        return False
    x, y, width, height = adjustment
    win32gui.SetWindowPos(hwnd, 0, x, y, width, height,
                          win32con.SWP_NOZORDER | win32con.SWP_NOACTIVATE)
    logger.info(f'Adjusted cloud browser window to {width}x{height}')
    return True


class CloudWindowFitter:
    """Adjust and verify each window once per browser process lifetime."""

    def __init__(self):
        self.process = None
        self.completed = set()
        self.pending = set()
        self.failures = {}

    def check(self, capture):
        process = getattr(getattr(capture, 'browser', None), '_process', None)
        if process is not self.process:
            self.process = process
            self.completed.clear()
            self.pending.clear()
            self.failures.clear()
        window = find_cloud_window(capture)
        if not window or process is None:
            return
        key = (process.pid, window[0])
        if key in self.completed or self.failures.get(key, 0) >= MAX_MEASUREMENT_FAILURES:
            return
        try:
            if key in self.pending:
                if measure_cloud_window(capture, window):
                    logger.warning('Cloud browser window still does not fit after adjustment')
                self.pending.remove(key)
                self.completed.add(key)
            elif adjust_cloud_window(capture, window):
                self.pending.add(key)
            else:
                self.completed.add(key)
            self.failures.pop(key, None)
        except InvalidWindowMeasurement as error:
            count = self.failures.get(key, 0) + 1
            self.failures[key] = count
            if count == MAX_MEASUREMENT_FAILURES:
                logger.warning(f'Could not measure cloud window after {count} attempts: {error}')
                self.pending.discard(key)


def monitor_cloud_window(exit_event):
    """Watch for new browser windows until the application exits."""
    if exit_event is None:
        return

    def monitor():
        from ok.device.capture_methods.browser import BrowserCaptureMethod

        fitter = CloudWindowFitter()
        while not exit_event.wait(2):
            try:
                manager = og.device_manager
                capture = getattr(manager, 'capture_method', None)
                if isinstance(capture, BrowserCaptureMethod):
                    fitter.check(capture)
            except Exception as error:
                logger.debug(f'Could not measure cloud browser window: {error}')

    threading.Thread(target=monitor, name='CloudWindowGeometry', daemon=True).start()
