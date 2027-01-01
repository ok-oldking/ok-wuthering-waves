"""Window of the packaged Mac app. Tasks run only through the guarded commands in macos_entry."""
from config import cloud_config_option, config as defaults

KEYS = ('debug', 'gui', 'config_folder', 'gui_icon', 'window_size', 'links', 'about', 'screenshots_folder',
        'gui_title', 'game_name', 'version')


def gui_config():
    config = {key: defaults[key] for key in KEYS}
    config.update(
        # No capture target and no tasks: the run bar and schedules cannot bypass the guarded commands.
        onetime_tasks=[], trigger_tasks=[], custom_tasks=False,
        custom_tabs=[['src.gui.MacForegroundTab', 'MacForegroundTab']],
        global_configs=[option for option in defaults['global_configs'] if option is not cloud_config_option],
        # Each command takes the instance lock itself. Holding it here would make the command end this window.
        check_mutex=False)
    return config


def start():
    import sys

    from ok import OK

    sys.argv = sys.argv[:1]
    OK(gui_config()).start()
    return 0
