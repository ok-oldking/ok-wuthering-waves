"""Browser capture settings and per-task limits for cloud input."""

from time import monotonic

from ok import og

ESC_GRACE = 3
BACK_LIMIT = 5
BACK_WINDOW = 10.0
RESOLUTIONS = {'1920x1080': (1920, 1080), '1600x900': (1600, 900), '1280x720': (1280, 720)}


def _settings():
    if og.global_config is None:
        return {}
    return og.global_config.get_config('Cloud Game')


def compat_enabled():
    return _settings().get('Compat Mode') is True


def apply_resolution(browser):
    resolution = RESOLUTIONS.get(_settings().get('Screen Resolution'))
    if resolution:
        browser['resolution'] = resolution


class BackBrake:
    def __init__(self):
        self._times = []
        self.warned = False

    def allow(self):
        now = monotonic()
        self._times = [t for t in self._times if now - t < BACK_WINDOW]
        if len(self._times) >= BACK_LIMIT:
            return False
        self._times.append(now)
        self.warned = False
        return True
