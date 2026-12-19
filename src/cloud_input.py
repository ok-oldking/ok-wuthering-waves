"""Cloud game input helpers: hide the real Windows cursor and middle-click in place.

OK-WW drives the browser cloud game over CDP (Chrome DevTools Protocol). CDP mouse
events do not move the real Windows cursor, so the OS arrow stays visible on top of
the game. The cloud game page asks for pointer lock to hide the cursor and turn
mouse movement into camera rotation; our automation fakes that lock, so the real
cursor is never hidden.

Worse, ``center_camera()`` middle-clicks at (0.5, 0.5); the browser interaction
moves the CDP mouse to that point first, and a pointer-locked game treats that move
as camera input. The result is a jumpy camera / wrong look sensitivity.

Both behaviours are opt-out via the ``Cloud Game`` settings:
  - ``Hide System Cursor`` (default True)
  - ``Middle Click Without Moving`` (default True)
Nothing is changed for local PC or Android devices.
"""
import ctypes
import atexit

from ok import Logger

logger = Logger.get_logger(__name__)

CONFIG_NAME = 'Cloud Game'
KEY_HIDE_CURSOR = 'Hide System Cursor'
KEY_MIDDLE_NO_MOVE = 'Middle Click Without Moving'

_state = {'cursor_hidden': False, 'hide_calls': 0}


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


def _cursor_visible():
    """Current OS cursor visibility via GetCursorInfo (no ref-count guessing)."""
    class CURSORINFO(ctypes.Structure):
        _fields_ = [('cbSize', ctypes.c_ulong), ('flags', ctypes.c_ulong),
                    ('hCursor', ctypes.c_void_p), ('ptScreenPos', ctypes.c_long * 2)]
    info = CURSORINFO()
    info.cbSize = ctypes.sizeof(CURSORINFO)
    if not ctypes.windll.user32.GetCursorInfo(ctypes.byref(info)):
        return None
    return bool(info.flags & 0x0001)  # CURSOR_SHOWING


def hide_system_cursor():
    """Hide the real cursor, tracking exactly how many ShowCursor calls we made."""
    if not _enabled(KEY_HIDE_CURSOR, True):
        return False
    if _state['cursor_hidden'] or getattr(ctypes, 'windll', None) is None:
        return _state['cursor_hidden']
    visible = _cursor_visible()
    if visible is False:
        _state['cursor_hidden'] = True  # already hidden by someone else; do not touch
        return True
    try:
        user32 = ctypes.windll.user32
        calls = 0
        # ShowCursor decrements an internal counter; hide only until OS reports hidden.
        while calls < 20 and _cursor_visible() is not False:
            user32.ShowCursor(False)
            calls += 1
        _state['hide_calls'] = calls
        _state['cursor_hidden'] = True
        atexit.register(restore_system_cursor)
        logger.info(f'cloud input: system cursor hidden ({calls} ShowCursor calls)')
        return True
    except Exception as exc:
        logger.warning(f'cloud input: hide cursor failed: {exc}')
        return False


def restore_system_cursor():
    """Undo exactly the ShowCursor calls made by hide_system_cursor()."""
    if not _state['cursor_hidden'] or getattr(ctypes, 'windll', None) is None:
        return False
    calls = _state.get('hide_calls', 0)
    _state['hide_calls'] = 0
    _state['cursor_hidden'] = False
    if not calls:
        return False
    try:
        for _ in range(calls):
            ctypes.windll.user32.ShowCursor(True)
        logger.info(f'cloud input: system cursor restored ({calls} calls)')
        return True
    except Exception as exc:
        logger.warning(f'cloud input: restore cursor failed: {exc}')
        return False


def middle_click_in_place(task=None, down_time=0.02):
    """Middle-click without moving the CDP mouse. Returns True when handled."""
    if not _enabled(KEY_MIDDLE_NO_MOVE, True) or task is None:
        return False
    try:
        task.mouse_down(key='middle')
        task.sleep(down_time)
        task.mouse_up(key='middle')
        return True
    except Exception as exc:
        logger.debug(f'cloud input: in-place middle click failed: {exc}')
        return False


def apply_cloud_input():
    """Called at cloud game startup. Returns applied state."""
    hidden = hide_system_cursor()
    return {'cursor_hidden': hidden, 'middle_no_move': _enabled(KEY_MIDDLE_NO_MOVE, True)}
