"""Cloud-only cursor styling and camera input on the browser capture loop."""
import threading

from ok import Logger, og

logger = Logger.get_logger(__name__)

KEY_HIDE_CURSOR = 'Hide System Cursor'
KEY_MIDDLE_NO_MOVE = 'Middle Click Without Moving'

# Affect only the current game document. No context init script, persistent
# storage or inline cursor changes survive a device switch or navigation.
HIDE_CURSOR_JS = """() => {
  if (!document.documentElement) return false;
  if (window.__okWWCursor) return true;
  const style = document.createElement('style');
  style.textContent = '* { cursor: none !important; }';
  const install = () => {
    if (!style.isConnected && document.documentElement) {
      (document.head || document.documentElement).appendChild(style);
    }
  };
  install();
  const observer = new MutationObserver(install);
  observer.observe(document, {childList: true, subtree: true});
  const restore = () => {
    observer.disconnect();
    window.removeEventListener('pagehide', restore);
    style.remove();
    delete window.__okWWCursor;
  };
  // A document in the back/forward cache may outlive this tab's selection.
  window.addEventListener('pagehide', restore);
  window.__okWWCursor = {style, restore};
  return true;
}"""

REMOVE_CURSOR_JS = """() => {
  window.__okWWCursor?.restore();
  return true;
}"""


def _enabled(key):
    settings = og.global_config.get_config('Cloud Game') if og.global_config else {}
    return settings.get(key, True)


def _evaluate(capture, page, script):
    async def evaluate():
        return page.is_closed() or await page.evaluate(script)

    if page.is_closed():
        return True
    if not capture.loop.is_running():
        return False
    return capture.run_in_loop(evaluate())


class CloudCursor:
    """Single writer. Retain the actual page even after capture replacement."""

    def __init__(self):
        self.current = None

    def restore(self):
        if self.current and _evaluate(*self.current, REMOVE_CURSOR_JS):
            self.current = None

    def sync(self):
        from ok.device.capture_methods.browser import BrowserCaptureMethod

        manager = og.device_manager
        preferred = manager.get_preferred_device() if manager else None
        capture = getattr(manager, 'capture_method', None)
        enabled = (preferred and preferred.get('device') == 'browser'
                   and isinstance(capture, BrowserCaptureMethod) and _enabled(KEY_HIDE_CURSOR))
        page = capture.page if enabled else None
        if self.current and self.current != (capture, page):
            self.restore()
        if page is not None and not page.is_closed() and capture.loop.is_running():
            # Repeat for a new document in the same tab after navigation.
            self.current = (capture, page)
            _evaluate(capture, page, HIDE_CURSOR_JS)

    def watch(self, exit_event):
        try:
            while not exit_event.wait(0.5):
                try:
                    self.sync()
                except Exception as exc:
                    logger.debug(f'Cloud cursor sync failed: {exc}')
        finally:
            self.restore()


def monitor_cloud_cursor(exit_event):
    if exit_event is not None:
        threading.Thread(target=CloudCursor().watch, args=(exit_event,),
                         name='CloudCursorWatch', daemon=True).start()


def middle_click_in_place(task, down_time=0.02):
    """Omitting coordinates prevents the browser from moving before mouse-down."""
    if not _enabled(KEY_MIDDLE_NO_MOVE):
        return False
    try:
        task.mouse_down(key='middle')
        task.sleep(down_time)
    except BaseException:
        try:
            task.mouse_up(key='middle')
        except Exception as exc:
            logger.debug(f'Cloud middle release failed during cancellation: {exc}')
        raise
    task.mouse_up(key='middle')
    return True
