"""Browser capture settings and per-task limits for cloud input."""

from time import monotonic

from ok import og

MAIN_LIMIT = 3
MAIN_WINDOW = 15.0
BACK_LIMIT = 5
BACK_WINDOW = 10.0
RESOLUTIONS = {'1920x1080': (1920, 1080), '1600x900': (1600, 900), '1280x720': (1280, 720)}
# 'Cloud Game' -> 'Mouse Lock Mode' mapped onto the framework's browser key. The framework only
# knows the generic key, so the app owns the option names and this mapping.
MOUSE_LOCK_MODES = {
    'Real Pointer Lock': 'real',
    'Absolute Coordinates': 'off',
    'Fake Lock (legacy)': 'fake',
}


def _settings():
    if og.global_config is None:
        return {}
    return og.global_config.get_config('Cloud Game')


def compat_enabled():
    return _settings().get('Compat Mode') is True


def pointer_lock_mode(settings):
    """The browser 'pointer_lock_mode' for these settings, or None to keep the framework default.

    A real lock makes the browser hide the system cursor for as long as it is held, so it is
    refused while the user asked to keep the cursor visible: granting it anyway would make that
    switch look broken.
    """
    mode = MOUSE_LOCK_MODES.get(settings.get('Mouse Lock Mode'))
    if mode == 'real' and settings.get('Hide System Cursor') is False:
        return 'off'
    return mode


def apply_browser_settings(browser):
    settings = _settings()
    if settings.get('Enable Cloud Game') is False:
        # DeviceManager already holds this dictionary when Globals runs, before discovery.
        browser.clear()
        return
    resolution = RESOLUTIONS.get(settings.get('Screen Resolution'))
    if resolution:
        browser['resolution'] = resolution
    mode = pointer_lock_mode(settings)
    if mode:
        browser['pointer_lock_mode'] = mode
    else:
        browser.pop('pointer_lock_mode', None)


class BackBrake:
    def __init__(self):
        self._times = []
        self._main_times = []
        self.warned = False

    def start_return(self):
        self._main_times.clear()

    def allow(self, returning_to_main):
        # Expire old attempts even during a single long login. Loading screens
        # can absorb the first few presses before a real menu appears.
        now = monotonic()
        self._times = [t for t in self._times if now - t < BACK_WINDOW]
        self._main_times = [t for t in self._main_times if now - t < MAIN_WINDOW]
        if len(self._times) >= BACK_LIMIT or (returning_to_main and len(self._main_times) >= MAIN_LIMIT):
            return False
        if returning_to_main:
            self._main_times.append(now)
        self._times.append(now)
        self.warned = False
        return True
