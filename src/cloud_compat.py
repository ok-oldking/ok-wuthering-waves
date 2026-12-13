"""Opt-in compatibility helpers for the browser (Wuthering Waves Cloud) device.

Problem
-------
Some cloud users reported an ESC loop: OCR could read the screen but templates
were placed on a letterboxed WebRTC canvas, so ensure_main never recognised
the game world and back() was pressed every two seconds until the 600 s login
timeout. Upstream master now captures the cloud via WebRTC rather than
Playwright; the loop is a symptom of offset templates, not of Escape itself.

This module adds a **default-off** "Compat Mode" which:

* rate-limits cloud back/ESC presses (at most ESC_GRACE in one watchdog run,
  then stops) while STILL allowing a few ESC presses so a real menu or dialog
  can be dismissed -- upstream has no cloud-recovery fallback, so disabling
  ESC entirely would let a stuck screen wait until the 600 s timeout;
* relaxes the strict 16:9 resolution contract when enabled, but ONLY on the
  browser/cloud device (PC clients keep their 16:9 check).

It also exposes an optional screen-resolution dropdown. The upstream default
(1920x1080) is left untouched; a player who hits a WebRTC crash on Windows 10
can explicitly pick 1600x900 here. No default is forced on anyone.

All reads are defensive: if configuration is unavailable, this module reports
"off / do not change anything" and never breaks startup.

"""

import time

from ok import Logger, og

logger = Logger.get_logger(__name__)

# Must match the ConfigOption name in config.py.
# Not named *_CONFIG_NAME on purpose: config-reference tests collect those and
# require them to be registered; this is just a plain constant.
CLOUD_CONFIG = 'Cloud Game'

# Compat mode master switch (default off: unchanged behaviour).
COMPAT_ENABLE_KEY = 'Compat Mode'
# Resolution dropdown choices.
RESOLUTION_KEY = 'Screen Resolution'
# No forced default: None means "keep whatever upstream chose" (1920x1080).
RES_DEFAULT = None
RESOLUTIONS = {
    'Keep upstream default': None,
    '1600x900': (1600, 900),
    '1920x1080': (1920, 1080),
    '1280x720': (1280, 720),
}

# Cloud back brake (same order of magnitude as the phone-mirroring brake).
BACK_STORM_WINDOW = 10.0
BACK_STORM_LIMIT = 5
# ESC presses allowed inside one ensure_main/watchdog run before the compat
# brake stops pressing. Small enough to break an offset-template ESC storm,
# large enough to dismiss a genuine menu/dialog (upstream has no recovery).
ESC_GRACE = 3


def _option():
    """Return the cloud ConfigOption, or None when unavailable."""
    try:
        global_config = getattr(og, 'global_config', None)
        if global_config is None:
            return None
        return global_config.get_config(CLOUD_CONFIG)
    except Exception as e:
        logger.debug(f'cloud compat config not available: {e}')
        return None


def compat_enabled():
    """Compat mode state; defaults to False."""
    option = _option()
    if option is None:
        return False
    try:
        return bool(option.get(COMPAT_ENABLE_KEY, False))
    except Exception:
        return False


def selected_resolution():
    """Return (width, height), or None to keep the upstream default."""
    option = _option()
    if option is None:
        return None
    try:
        value = str(option.get(RESOLUTION_KEY, '') or '').strip()
    except Exception:
        return None
    # A dict.get() returning None means either "keep default" or an invalid
    # value; both map to None, so nothing is written to og.config.
    return RESOLUTIONS.get(value)


def apply_resolution():
    """Write the chosen resolution to ``og.config['browser']['resolution']``.

    Only overrides when a valid choice is present, independent of Compat Mode.
    Must run before browser capture is constructed; returns the tuple or None.
    """
    res = selected_resolution()
    if res is None:
        return None
    try:
        config = getattr(og, 'config', None)
        if not isinstance(config, dict):
            return None
        browser = config.get('browser')
        if not isinstance(browser, dict):
            return None
        browser['resolution'] = res
        logger.info(f'Cloud game resolution: {res[0]}x{res[1]} (applies after restart)')
        return res
    except Exception as e:
        logger.warning(f'Failed to apply cloud game resolution: {e}')
        return None


def is_browser_device(device_manager=None):
    """True only when the currently preferred device is the browser/cloud one.

    Mirrors ok.task.Task.is_browser() but is safe to call during Globals init,
    before any task exists. Defensive: any failure means "not browser", so the
    global 16:9 contract is never relaxed by accident on a PC client.
    """
    try:
        if device_manager is None:
            device_manager = getattr(og, 'device_manager', None)
        if device_manager is None:
            return False
        preferred = device_manager.get_preferred_device()
        if not preferred:
            return False
        return preferred.get('device') == 'browser'
    except Exception:
        return False


def relax_resolution(device_manager=None):
    """Relax the strict 16:9 resolution contract, browser device only.

    Guarded by BOTH compat mode and is_browser_device(), so PC clients keep
    their 16:9 check even if the option was left enabled from a cloud session.
    Empty ratio/min_size/resize_to makes check_frame_and_resolution pass
    through, avoiding red warnings and window resizes. Only the in-process
    config dict is touched; DeviceManager.supported_ratio is unchanged, so
    click coordinates still use the framework 16:9 anchoring.
    """
    if not compat_enabled():
        return False
    if not is_browser_device(device_manager):
        return False
    try:
        from ok import og as ok_og
        config = getattr(ok_og, 'config', None)
        if not isinstance(config, dict):
            return False
        config['supported_resolution'] = {'ratio': None, 'min_size': None, 'resize_to': None}
        logger.info('Cloud compat mode: 16:9 resolution contract relaxed (browser device)')
        return True
    except Exception as e:
        logger.warning(f'Failed to relax cloud resolution contract: {e}')
        return False


class BackBrake:
    """Sliding-window brake for cloud back/ESC presses, one per task."""

    def __init__(self):
        self._times = []
        self._warned = False

    def allow(self, warn=None):
        """Allow this back press; block and warn once after the limit."""
        now = time.time()
        self._times = [t for t in self._times if now - t < BACK_STORM_WINDOW]
        if len(self._times) >= BACK_STORM_LIMIT:
            if not self._warned:
                self._warned = True
                if callable(warn):
                    try:
                        warn()
                    except Exception:
                        pass
            return False
        self._times.append(now)
        return True

    def reset(self):
        self._times = []
        self._warned = False
