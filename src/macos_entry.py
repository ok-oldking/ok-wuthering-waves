"""Foreground-only project launcher. Connect to one client and never accept prompts."""
import argparse
import os
from pathlib import Path
import re
import sys
import time

from src.macos_daily import require, world


def entry_text(tip):
    tip = re.sub(r'[^a-z0-9\u4e00-\u9fff]', '', tip.lower())
    return tip in ('taptolandinsolaris3', '点击进入索拉里斯', '点击前往索拉里斯', '点击进入游戏', '点击连接')


def landing(task):
    if not entry_text(''.join(b.name for b in task.ocr(.29, .923, .71, .993, log=False))):
        return False
    region = task.ocr(.376, .756, .622, .828, log=False)
    return (any(b.name.strip() in ('Asia', '亚洲', '亚服') for b in region)
            and not task.ocr(.20, .23, .8, .72, log=False)
            and not task.find_one('login_close', horizontal_variance=.15, vertical_variance=.1)
            and not task.find_monthly_card())


def enter_world(task):
    if world(task):
        return 'already_in_world'
    require(task.wait_until(lambda: world(task) or landing(task), time_out=45),
            'Signed-in landing page not confirmed')
    if world(task):
        return 'already_in_world'
    task.sleep(.6)
    task.next_frame()
    require(landing(task), 'Landing page changed')
    check_console(task.executor.device_manager)
    task.click(.503, .926)
    require(task.wait_until(lambda: world(task), time_out=90), 'World not confirmed after one entry tap')
    task.sleep(2)
    task.next_frame()
    require(world(task) and not task.find_monthly_card(), 'Unexpected dialog after loading')
    return 'entered'


def check_console(manager):
    import Quartz as q
    session = q.CGSessionCopyCurrentDictionary()
    require(session and session.get(q.kCGSessionOnConsoleKey) and not session.get('CGSSessionScreenIsLocked')
            and os.stat('/dev/console').st_uid == os.getuid() and not q.CGDisplayIsAsleep(q.CGMainDisplayID()),
            'Active console required')
    require(all(s.granted for s in manager.macos_permission_status()), 'Screen Recording and Accessibility required')
    require(q.CGEventSourceSecondsSinceLastEventType(0, q.kCGAnyInputEventType) > 5
            and not q.CGEventSourceFlagsState(0) & 0xfe0000
            and not any(q.CGEventSourceButtonState(0, n) for n in range(3)), 'User input in progress')


def game_process(kit, bundle):
    apps = kit.NSRunningApplication.runningApplicationsWithBundleIdentifier_(bundle)
    require(len(apps) <= 1, 'Multiple game instances')
    if apps:
        return apps[0]
    workspace = kit.NSWorkspace.sharedWorkspace()
    url = workspace.URLForApplicationWithBundleIdentifier_(bundle)
    require(url and kit.NSBundle.bundleWithURL_(url).bundleIdentifier() == bundle, 'Game not installed')
    print('WW cold launch', url.path(), flush=True)
    app, error = workspace.launchApplicationAtURL_options_configuration_error_(url, 0, {}, None)
    require(app and not error and app.bundleIdentifier() == bundle, 'Game launch failed')
    return app


def wait_for_game(app, game, window):
    """Watch only. Login overlays can temporarily own the foreground during startup."""
    import AppKit
    from src.task.DailyTask import DailyTask
    from src.task.BaseWWTask import convert_bw

    manager = app.device_manager
    daily = app.get_onetime_task(DailyTask)
    target = manager.window_target
    end = time.monotonic() + 90
    while time.monotonic() < end:
        AppKit.NSRunLoop.currentRunLoop().runUntilDate_(AppKit.NSDate.dateWithTimeIntervalSinceNow_(.35))
        require(game.isActive() and not game.isTerminated(), 'Game is no longer active')
        require(target.process_id == window.process_id and target.window_id == window.window_id,
                'Game window changed during startup')
        if not target.is_foreground():
            continue
        packet = manager.capture_method.wait_until_ready(timeout=4, recover=False)
        require(packet.frame.shape == (1080, 1920, 3), 'Game changed resolution')
        if (daily.find_one('world_earth_icon', frame=packet.frame, threshold=.55, frame_processor=convert_bw)
                and any(daily.find_one(f'char_{n}_text', frame=packet.frame, threshold=.8,
                                       horizontal_variance=.005) for n in (1, 2, 3))):
            return packet
        words = app.task_executor.ocr_lib().ocr(packet.frame[997:1072, 557:1363])[0] or []
        if entry_text(''.join(word[1][0] for word in words)):
            return packet
    raise RuntimeError('No landing page or world. Check the game for a prompt.')


def disable_triggers(executor):
    """Triggers are on by default, and the headless profile has no switch to turn them off."""
    for task in executor.trigger_tasks:
        if task.enabled:
            task.disable()


def connect(app):
    import AppKit
    from src.macos_config import BUNDLE

    manager = app.device_manager
    check_console(manager)
    game = game_process(AppKit, BUNDLE)
    pid = game.processIdentifier()
    print('WW process', pid, game.bundleURL().path(), flush=True)
    end = time.monotonic() + 90
    # AppKit only publishes changes to NSRunningApplication state between
    # main run loop turns. The headless CLI has no Qt event loop.
    stable_since = None
    while time.monotonic() < end and not game.isTerminated():
        AppKit.NSRunLoop.currentRunLoop().runUntilDate_(AppKit.NSDate.dateWithTimeIntervalSinceNow_(.25))
        window = manager.discover_macos_windows().selected
        if (window and window.process_id == pid and window.bundle_identifier == BUNDLE and game.isActive()
                and window.outer_geometry.width == 1920 and window.outer_geometry.height == 1080):
            if stable_since is None or stable_since[0] != window.window_id:
                stable_since = (window.window_id, time.monotonic())
            elif time.monotonic() - stable_since[1] > 1:
                break
        else:
            stable_since = None
    else:
        raise RuntimeError('No active 1920x1080 game window')
    first = manager.prepare_macos_capture(manual_window_id=window.window_id)
    second = wait_for_game(app, game, window)
    target = manager.window_target
    require(target.process_id == pid and target.window_id == window.window_id and target.is_foreground()
            and second.sequence > first.sequence and second.captured_monotonic > first.captured_monotonic
            and second.frame.shape == (1080, 1920, 3)
            and all(second.geometry.frame_pixel_to_global_point(*p) == p for p in ((0, 0), (960, 540), (1919, 1079))),
            'Unverified foreground or pixel mapping')
    print('WW window', window.window_id, first.sequence, second.sequence, second.geometry.global_content_geometry,
          flush=True)
    check_console(manager)


def default_action():
    """Opening the packaged app shows its window. It must never start the game by itself."""
    import pyappify
    return 'gui' if pyappify.is_package_install() else 'enter'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('action', choices=['enter', 'status', 'daily', 'mcp', 'gui'], default=default_action(),
                        nargs='?')
    action = parser.parse_args().action
    if action == 'gui':
        from src.macos_gui import start
        return start()

    from ok import OK, og
    from ok.core.mcp_runner import McpTaskRunner
    from src.macos_config import config

    sys.argv = [sys.argv[0], '--headless']
    if action == 'mcp':
        config['mcp'] = {'enabled': True, 'port': 0}
    app = OK(config)
    manager = app.device_manager
    runner = None
    try:
        disable_triggers(app.task_executor)
        require(not any(t.enabled for t in app.task_executor.get_all_tasks()), 'Unexpected concurrent task')
        connect(app)
        app.task_executor.mac_action = action
        manager.interaction.on_run()
        if action == 'mcp':
            # Explicit foreground start, exactly like the daily command. Never rearm on a tool call.
            app.start_mcp_server()
            app.start()
            return 0
        runner = McpTaskRunner(app.task_executor, app.headless_app, app.screenshot, task_manager=og.task_manager)
        record = runner.run_task(str(Path(__file__).with_name('macos_task.py').resolve()))
        end = time.monotonic() + (1200 if action == 'daily' else 180)
        while record['state'] not in ('succeeded', 'failed', 'cancelled'):
            if time.monotonic() > end or not manager.interaction.guard.is_open:
                runner.stop_task(record['run_id'])
                raise RuntimeError('Input guard closed or time limit reached')
            time.sleep(.2)
            record = runner.get_run_status(record['run_id'])
        print('WW result', record['state'], record.get('result'), record.get('error'), record['log_path'])
        return int(record['state'] != 'succeeded')
    finally:
        try:
            interaction = manager.interaction
            if getattr(interaction, 'held_state', None) is not None:
                interaction.stop()
                held = interaction.held_state.snapshot()
                print('WW release', held, interaction.release_failed)
                require(not held.keys and not held.buttons and not interaction.release_failed, 'Input cleanup failed')
        finally:
            if runner:
                runner.close()
            if action == 'mcp':
                app.stop_mcp_server()
            app.quit()
            manager.close()
