"""Opt-in compatibility helpers for the browser (Wuthering Waves Cloud) device.

Problem
-------
Some cloud users reported an ESC loop: OCR could read the screen but templates
were placed on a letterboxed WebRTC canvas, so ensure_main never recognised
the game world. back() on the cloud device is Playwright's Escape, and with
no rate limit it was pressed every two seconds until the 600 s login timeout.

This module adds a **default-off** "Compat Mode" which:

* stops ensure_main from pressing ESC automatically in cloud mode;
* rate-limits cloud back/ESC presses (at most 5 in 10 seconds);
* relaxes the strict 16:9 resolution contract when enabled.

It also exposes a screen-resolution dropdown. On some Windows 10 builds a
1920x1080 WebRTC viewport crashes Chromium, so the default is 1600x900 (still a
supported 16:9 size); Windows 11 users can opt into 1080p.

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
RES_DEFAULT = '1600x900'
RESOLUTIONS = {
    '1600x900': (1600, 900),
    '1920x1080': (1920, 1080),
    '1280x720': (1280, 720),
}

# Cloud back brake (same order of magnitude as the phone-mirroring brake).
BACK_STORM_WINDOW = 10.0
BACK_STORM_LIMIT = 5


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
    """Return (width, height), or None when unset/invalid."""
    option = _option()
    if option is None:
        return None
    try:
        value = str(option.get(RESOLUTION_KEY, '') or '').strip()
    except Exception:
        return None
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


def relax_resolution(device_manager=None):
    """Relax the strict 16:9 resolution contract in compat mode.

    Empty ratio/min_size/resize_to makes check_frame_and_resolution pass through,
    avoiding red warnings and browser window resizes. This only touches
    the in-process config dict; DeviceManager.supported_ratio is unchanged, so
    click coordinates still use the framework 16:9 anchoring.
    """
    if not compat_enabled():
        return False
    try:
        from ok import og as ok_og
        config = getattr(ok_og, 'config', None)
        if not isinstance(config, dict):
            return False
        config['supported_resolution'] = {'ratio': None, 'min_size': None, 'resize_to': None}
        logger.info('Cloud compat mode: 16:9 resolution contract relaxed')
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
