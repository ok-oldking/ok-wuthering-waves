"""Cloud-game input helpers: hide the real Windows cursor and middle-click in place.

Background
----------
Cloud Wuthering Waves runs in a browser. OK-WW drives it through CDP, so
``page.mouse.move`` never moves the real Windows cursor, leaving a system arrow
drawn on top of the game. The game page uses pointer lock to hide the cursor and
to treat mouse movement as look input; our fake pointer lock does not hide the
real cursor. Worse, ``center_camera()`` clicks middle at (0.5, 0.5) which first
moves the CDP mouse to the centre - under pointer lock the game reads that move
as a turn, producing jumpy camera / wrong sensitivity.

This module provides:
- ``hide_system_cursor()`` / ``restore_system_cursor()``: paired, idempotent
  ShowCursor reference-counting; always restored at exit.
- ``middle_click_in_place()``: a middle click that does not move the CDP mouse.
- ``apply_cloud_input()``: apply the settings when a cloud device starts.

All switches are read from the ``Cloud Game`` global config, defaulting to on.
Failures are logged only and never break a task.
"""
from __future__ import annotations

import ctypes
import atexit

from ok import Logger

logger = Logger.get_logger(__name__)

CONFIG_NAME = 'Cloud Game'
KEY_HIDE_CURSOR = 'Hide System Cursor'
KEY_MIDDLE_NO_MOVE = 'Middle Click Without Moving Mouse'

_state = {
    'cursor_hidden': False,
}
_registered_atexit = False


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


def _setting_enabled(key: str, default: bool) -> bool:
    cfg = _cloud_config()
    if key not in cfg:
        return default
    return bool(cfg.get(key))


def hide_system_cursor() -> bool:
    """Hide the real cursor (ShowCursor refcount, idempotent)."""
    if not _setting_enabled(KEY_HIDE_CURSOR, True):
        return False
    if _state['cursor_hidden']:
        return True
    if getattr(ctypes, 'windll', None) is None:
        return False
    try:
        user32 = ctypes.windll.user32
        # ShowCursor is reference-counted: decrement until hidden (20 is plenty
        # to cancel the system count), and mirror it on restore.
        for _ in range(20):
            if user32.ShowCursor(False) < 0:
                break
        _state['cursor_hidden'] = True
        logger.info('cloud input: system cursor hidden')
        return True
    except Exception as exc:
        logger.warning(f'cloud input: hide cursor failed: {exc}')
        return False


def restore_system_cursor() -> bool:
    """Restore the real cursor (paired ShowCursor(True)). Idempotent."""
    if not _state['cursor_hidden']:
        return False
    if getattr(ctypes, 'windll', None) is None:
        return False
    try:
        user32 = ctypes.windll.user32
        for _ in range(20):
            if user32.ShowCursor(True) >= 0:
                break
        _state['cursor_hidden'] = False
        logger.info('cloud input: system cursor restored')
        return True
    except Exception as exc:
        logger.warning(f'cloud input: restore cursor failed: {exc}')
        return False


def middle_click_in_place(task=None, down_time: float = 0.02) -> bool:
    """Middle click without moving the CDP mouse.

    Return True if the in-place path was used; False if the setting is off or
    the task is missing, so the caller falls back to the original behaviour.
    """
    if not _setting_enabled(KEY_MIDDLE_NO_MOVE, True):
        return False
    if task is None:
        return False
    try:
        # browser.py accepts key='middle' with no coordinates and skips the move.
        task.mouse_down(key='middle', name='center_camera_in_place')
        task.sleep(down_time)
        task.mouse_up(key='middle')
        return True
    except Exception as exc:
        logger.debug(f'cloud input: in-place middle click failed: {exc}')
        return False


def apply_cloud_input() -> dict:
    """Apply input helpers when a cloud device starts. Returns a status dict."""
    global _registered_atexit
    hidden = hide_system_cursor()
    if hidden and not _registered_atexit:
        atexit.register(restore_system_cursor)
        _registered_atexit = True
    return {
        'cursor_hidden': hidden,
        'middle_no_move': _setting_enabled(KEY_MIDDLE_NO_MOVE, True),
    }


def status() -> dict:
    return dict(_state)
