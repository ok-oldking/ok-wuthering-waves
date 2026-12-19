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

_state = {'cursor_hidden': False}


def _cloud_config():
    try:
        from ok import og
        executor = getattr(og, 'executor', None)
        if executor is None or executor.global_config is None:
            return {}
        cfg = executor.global_config.get_config(CONFIG_NAME)
        return cfg if isinstance(cfg, dict) else {}
    except Exception:
        return {}


def _enabled(key, default):
    cfg = _cloud_config()
    return default if key not in cfg else bool(cfg.get(key))


def hide_system_cursor():
    """Hide the real cursor with ShowCursor reference counting (idempotent)."""
    if not _enabled(KEY_HIDE_CURSOR, True):
        return False
    if _state['cursor_hidden'] or getattr(ctypes, 'windll', None) is None:
        return _state['cursor_hidden']
    try:
        for _ in range(20):
            if ctypes.windll.user32.ShowCursor(False) < 0:
                break
        _state['cursor_hidden'] = True
        atexit.register(restore_system_cursor)
        logger.info('cloud input: system cursor hidden')
        return True
    except Exception as exc:
        logger.warning(f'cloud input: hide cursor failed: {exc}')
        return False


def restore_system_cursor():
    """Restore the real cursor (paired ShowCursor calls). Idempotent."""
    if not _state['cursor_hidden'] or getattr(ctypes, 'windll', None) is None:
        return False
    try:
        for _ in range(20):
            if ctypes.windll.user32.ShowCursor(True) >= 0:
                break
        _state['cursor_hidden'] = False
        logger.info('cloud input: system cursor restored')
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
