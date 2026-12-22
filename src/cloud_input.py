"""Cloud game input helpers: hide the browser page cursor and middle-click in place.

OK-WW drives the browser cloud game over CDP (Chrome DevTools Protocol). CDP mouse
events do not move the real Windows cursor, so an OS arrow can stay on top of the
game. A cloud game normally asks for pointer lock to hide its own cursor, but our
automation fakes that lock, so the real arrow is never hidden.

Win32 ``ShowCursor`` keeps a thread-scoped visibility counter: a call from this
process's thread only affects cursors over windows owned by that thread, and the
browser window belongs to the browser thread, so it cannot hide the arrow there.
The reliable cross-process fix is to set ``cursor: none`` on the browser page
itself; Chromium then stops drawing a cursor over that viewport. CDP clicks still
work unaffected.

The browser capture method owns the Playwright context and page; we reach it
through ``og.device_manager.capture_method`` (the same route ``cloud_window.py``
uses) and:
  - register the hide script on the context once (runs on every navigation),
  - evaluate it on the currently loaded page.

``center_camera()`` also middle-clicks at (0.5, 0.5); the browser interaction
moves the CDP mouse there first, and a pointer-locked game treats that move as
camera input. The in-place middle click skips that move.

Both behaviours are opt-out via the ``Cloud Game`` settings:
  - ``Hide System Cursor`` (default True)
  - ``Middle Click Without Moving`` (default True)
Nothing is changed for local PC or Android devices.
"""
import threading

from ok import Logger

logger = Logger.get_logger(__name__)

CONFIG_NAME = 'Cloud Game'
KEY_HIDE_CURSOR = 'Hide System Cursor'
KEY_MIDDLE_NO_MOVE = 'Middle Click Without Moving'

# Page-layer cursor hide. An init script runs at document-start, when
# ``document.documentElement`` may still be null; installing there throws and a
# guard flag set before install would make later evaluate() calls short-circuit,
# leaving cursor:none uninstalled. So install() only reports success, the guard
# is set after success, and the script retries on DOMContentLoaded /
# readystatechange / pointerlockchange. A light MutationObserver re-attaches the
# style if game UI / the framework resets the cursor or rebuilds nodes.
#
# The observer instance and the readiness/lock handlers are retained on
# ``window`` so the revert script can disconnect/remove them; otherwise the
# style removal itself fires the observer callback and re-adds the style. The
# disabled state survives reloads in ``localStorage``: the context init script
# is registered once and still runs on the next navigation, so it must bail
# out when the user/device switched away.
HIDE_CURSOR_JS = '''() => {
  let disabled = false;
  try {
    disabled = localStorage.getItem('__okHideCursorDisabled') === '1';
  } catch (e) {}
  if (disabled) {
    return false;
  }
  try {
    localStorage.removeItem('__okHideCursorDisabled');
  } catch (e) {}

  const install = () => {
    const root = document.documentElement;
    if (!root) {
      return false;
    }
    if (!document.getElementById('__okHideCursorStyle')) {
      const style = document.createElement('style');
      style.id = '__okHideCursorStyle';
      style.textContent = 'html, body, video, canvas, iframe, * { cursor: none !important; }';
      (document.head || root).appendChild(style);
    }
    if (document.body && document.body.style.cursor !== 'none') {
      document.body.style.cursor = 'none';
    }
    return true;
  };

  const watch = () => {
    if (window.__okHideCursorObserved || !document.documentElement) {
      return;
    }
    const observer = new MutationObserver(install);
    observer.observe(document.documentElement, {
      childList: true, subtree: true,
    });
    window.__okHideCursorObserver = observer;
    window.__okHideCursorObserved = true;
  };

  const handlers = ['DOMContentLoaded', 'readystatechange', 'pointerlockchange'];
  if (!window.__okHideCursorListening) {
    window.__okHideCursorListening = true;
    const onReady = () => { install(); watch(); };
    window.__okHideCursorHandlers = {
      DOMContentLoaded: onReady,
      readystatechange: onReady,
      pointerlockchange: onReady,
    };
    handlers.forEach((type) => document.addEventListener(type, onReady));
  }

  if (install()) {
    window.__okHideCursor = true;
  }
  watch();
  return install();
}'''

# Best-effort removal when leaving the browser device: disconnect the watcher,
# detach the retained listeners, drop the injected style, reset the body cursor,
# and persist the disabled state across reloads. The browser page is not
# captured for local devices, so this only matters if that window is brought
# forward again later.
REMOVE_CURSOR_JS = '''() => {
  // 1. Disconnect the watcher before touching the DOM: removing the style node
  //    is itself a childList mutation, and without disconnecting its install()
  //    callback would immediately re-add the style.
  if (window.__okHideCursorObserver) {
    try {
      window.__okHideCursorObserver.disconnect();
    } catch (e) {}
    window.__okHideCursorObserver = null;
  }

  // 2. Detach the retained readiness/lock handlers so later events do not
  //    re-install the style.
  if (window.__okHideCursorHandlers) {
    for (const type of Object.keys(window.__okHideCursorHandlers)) {
      document.removeEventListener(type, window.__okHideCursorHandlers[type]);
    }
    window.__okHideCursorHandlers = null;
  }

  // 3. Drop the injected style and reset the body cursor.
  const style = document.getElementById('__okHideCursorStyle');
  if (style) style.remove();
  if (document.body) document.body.style.cursor = '';

  // 4. Clear in-page guards and persist the disabled state across reloads and
  //    future navigation init scripts.
  window.__okHideCursor = undefined;
  window.__okHideCursorObserved = undefined;
  window.__okHideCursorListening = undefined;
  try {
    localStorage.setItem('__okHideCursorDisabled', '1');
  } catch (e) {}
  return true;
}'''

# Clears the persisted disabled flag on a deliberate apply. The context init
# script still honors the flag on future navigation; the automation selects
# the browser device again via this explicit path, so it opts back in.
CLEAR_DISABLED_JS = '''() => {
  try {
    localStorage.removeItem('__okHideCursorDisabled');
  } catch (e) {}
  return true;
}'''

_state = {
    'active': False,          # a browser cloud device is selected
    'init_context': None,     # context the init script was registered on
    'watch_thread': None,
    'stop_event': None,
}


def _cloud_config():
    from ok import og
    executor = getattr(og, 'executor', None)
    if executor is None or executor.global_config is None:
        return {}
    cfg = executor.global_config.get_config(CONFIG_NAME)
    return cfg if isinstance(cfg, dict) else {}


def _enabled(key, default):
    # An explicit False always wins. Only a missing key uses the default.
    cfg = _cloud_config()
    return default if key not in cfg else bool(cfg.get(key))


def _browser_capture():
    """Return the active browser capture method, or None when another device is up."""
    from ok import og
    from ok.device.capture_methods.browser import BrowserCaptureMethod
    manager = getattr(og, 'device_manager', None)
    capture = getattr(manager, 'capture_method', None)
    return capture if isinstance(capture, BrowserCaptureMethod) else None


def _run(capture, coro):
    """Run a coroutine on the capture's own asyncio loop; swallow failures."""
    try:
        capture.run_in_loop(coro)
    except Exception as exc:
        logger.debug(f'cloud input: browser call failed: {exc}')


def _apply_cursor_hide(capture):
    """Register the hide script on the context and apply it to the live page."""
    context = getattr(capture, 'browser', None)
    if context is not None and _state['init_context'] != id(context):
        # Register on the persistent context once per context: the script runs
        # on every future navigation / reload.
        async def _init():
            await context.add_init_script(script=f'({HIDE_CURSOR_JS})()')
        _run(capture, _init())
        _state['init_context'] = id(context)

    # The init script only runs on future navigations, so apply it to the page
    # that is already loaded.
    page = getattr(capture, 'page', None)
    if page is not None and not page.is_closed():
        async def _eval():
            # An explicit apply opts back in: drop the persisted disabled flag
            # before the hide script reads it.
            await page.evaluate(CLEAR_DISABLED_JS)
            await page.evaluate(HIDE_CURSOR_JS)
        _run(capture, _eval())
        return True
    return False


def _revert_page_cursor(capture):
    page = getattr(capture, 'page', None)
    if page is not None and not page.is_closed():
        async def _eval():
            await page.evaluate(REMOVE_CURSOR_JS)
        _run(capture, _eval())


def _watch_loop():
    stop = _state['stop_event']
    while not stop.wait(1.0):
        if not _state['active'] or not _enabled(KEY_HIDE_CURSOR, True):
            continue
        try:
            capture = _browser_capture()
            if capture is not None:
                _apply_cursor_hide(capture)
        except Exception as exc:
            logger.debug(f'cloud input: cursor watch failed: {exc}')


def _ensure_watch_thread():
    if _state['stop_event'] is None or _state['stop_event'].is_set():
        _state['stop_event'] = threading.Event()
    thread = _state['watch_thread']
    if thread is None or not thread.is_alive():
        _state['watch_thread'] = threading.Thread(
            target=_watch_loop, name='CloudCursorWatch', daemon=True)
        _state['watch_thread'].start()


def _stop_watch():
    _state['active'] = False
    if _state['stop_event'] is not None:
        _state['stop_event'].set()
    _state['watch_thread'] = None
    _state['init_context'] = None


def _release_middle(task):
    """Best-effort middle-button release; never masks the original stop."""
    try:
        task.mouse_up(key='middle')
    except Exception as exc:
        logger.debug(f'cloud input: middle release failed: {exc}')


def middle_click_in_place(task=None, down_time=0.02):
    """Middle-click without moving the CDP mouse. Returns True when handled.

    If the task is stopped mid-press the middle button is still released, and
    the stop signal is re-raised so the caller does not fall back to a second
    original click.
    """
    if not _enabled(KEY_MIDDLE_NO_MOVE, True) or task is None:
        return False
    task.mouse_down(key='middle')
    try:
        task.sleep(down_time)
    except BaseException:
        _release_middle(task)
        raise
    _release_middle(task)
    return True


def sync_for_device(preferred=None):
    """Align the cloud input state with the selected device.

    A browser cloud device gets the page cursor hidden. Any other device stops
    the watch and best-effort restores the browser page cursor, so switching
    back from the cloud to the local PC leaves the OS cursor untouched.
    """
    is_browser = isinstance(preferred, dict) and preferred.get('device') == 'browser'
    if is_browser:
        _state['active'] = True
        if _enabled(KEY_HIDE_CURSOR, True):
            _ensure_watch_thread()
            capture = _browser_capture()
            if capture is not None:
                _apply_cursor_hide(capture)
        return {'cursor_active': True,
                'middle_no_move': _enabled(KEY_MIDDLE_NO_MOVE, True)}

    _state['active'] = False
    try:
        capture = _browser_capture()
        if capture is not None:
            _revert_page_cursor(capture)
    except Exception as exc:
        logger.debug(f'cloud input: revert failed: {exc}')
    _stop_watch()
    return {'cursor_active': False,
            'middle_no_move': _enabled(KEY_MIDDLE_NO_MOVE, True)}


def apply_cloud_input():
    """Called at cloud game startup. Returns applied state."""
    return sync_for_device({'device': 'browser'})
