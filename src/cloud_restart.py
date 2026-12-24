"""云鸣潮（浏览器云游戏）出错后的自动恢复：重启浏览器 → 重新进入大世界 → 重跑。

云游戏是网页应用，长时间挂机常见的失败是画面卡死、连续识别超时、断线错误页。
这时页面内存里的会话/播放器已经坏了，reload 救不回来，只能关掉浏览器、用同一份
浏览器配置重开一个实例。任务里遇到这类异常时只会试一两次弹窗重试就停掉，挂机
一夜等于白挂。

本模块只用 ok-script 的公共接口重启浏览器，不需要框架私有 API::

    manager.capture_method.close()
    capture = BrowserCaptureMethod(manager.browser_config, manager.exit_event)
    manager.capture_method, manager.interaction = capture, BrowserInteraction(capture)
    capture.start_browser()

重启不可用时回退成页面 reload；两者都失败也照样把任务重跑一次，因为有些异常
只是识别抖动，与页面本身无关。

用法::

    from src.cloud_restart import run_with_cloud_restart

    def run(self):
        return run_with_cloud_restart(self, self.do_something, name=self.name)
"""

from __future__ import annotations

from typing import Callable

from ok import Logger, TaskDisabledException

logger = Logger.get_logger(__name__)

# 默认最多重启 5 次，避免永久性错误上无限循环重启。
DEFAULT_MAX_RESTARTS = 5
# 刷新后给浏览器一点时间加载 DOM/播放器，再开始识别画面。
PAGE_SETTLE_SECONDS = 5
# 同样的错误连续出现这么多次，说明重启解决不了（代码/配置错误），提前停止。
REPEAT_ERROR_LIMIT = 3

# 这些异常永远不应该被"重启重跑"吞掉。
_NEVER_RETRY = (TaskDisabledException, SystemExit, KeyboardInterrupt)


def is_cloud_game(task) -> bool:
    """当前设备是不是浏览器云游戏。判断不出来按否处理。"""
    try:
        return bool(task.is_browser())
    except Exception:  # pragma: no cover - 设备尚未就绪时取不到
        return False


def _is_stopped(task) -> bool:
    executor = getattr(task, 'executor', None)
    event = getattr(executor, 'exit_event', None)
    return bool(event is not None and event.is_set())


def _device_manager(task):
    return getattr(getattr(task, 'executor', None), 'device_manager', None)


def _browser_capture(task):
    capture = getattr(_device_manager(task), 'capture_method', None)
    if capture is None or type(capture).__name__ != 'BrowserCaptureMethod':
        return None
    return capture


def _error_signature(error: BaseException) -> tuple:
    """用于判断是不是同一个错误反复出现。"""
    return (type(error).__name__, str(error)[:200])


def _max_restarts(task, override=None) -> int:
    if override is not None:
        try:
            return max(0, int(override))
        except (TypeError, ValueError):
            return DEFAULT_MAX_RESTARTS
    saved = getattr(task, 'config', None) or {}
    if isinstance(saved, dict):
        for key in ('Cloud Error Restarts', 'CloudAutoRestartCount'):
            if key in saved:
                try:
                    return max(0, int(saved[key]))
                except (TypeError, ValueError):
                    break
    return DEFAULT_MAX_RESTARTS


async def _reload_async(capture) -> bool:
    page = getattr(capture, 'page', None)
    if page is None:
        return False
    await page.reload(wait_until='domcontentloaded', timeout=30000)
    return True


def reload_page(task) -> bool:
    """刷新云游戏页面（不能重启浏览器时的回退）。"""
    capture = _browser_capture(task)
    runner = getattr(capture, 'run_in_loop', None) if capture is not None else None
    if runner is None:
        return False
    try:
        return bool(runner(_reload_async(capture)))
    except Exception as error:  # pragma: no cover - 取决于实时浏览器
        logger.warning(f'cloud_restart: failed to reload the cloud page: {error}')
        return False


def restart_browser(task) -> bool:
    """关掉旧浏览器实例，用同一份浏览器配置重开一个。

    云游戏断线或页面卡死后，页面里的会话已经损坏，只有重开浏览器才能可靠恢复。
    """
    manager = _device_manager(task)
    if manager is None:
        return False
    capture = getattr(manager, 'capture_method', None)
    if capture is not None:
        try:
            capture.close()
        except Exception as error:  # pragma: no cover - 取决于实时浏览器
            logger.warning(f'cloud_restart: failed to close the old browser: {error}')
    manager.capture_method = None

    try:
        from ok.device.capture import BrowserCaptureMethod
        from ok.device.interaction import BrowserInteraction
    except Exception as error:  # pragma: no cover - 依赖安装不全时
        logger.warning(f'cloud_restart: cannot import browser classes: {error}')
        return False

    browser_config = getattr(manager, 'browser_config', None) or {}
    new_capture = BrowserCaptureMethod(
        browser_config, getattr(manager, 'exit_event', None),
        global_config=getattr(manager, 'global_config', None))
    manager.capture_method = new_capture
    manager.interaction = BrowserInteraction(new_capture)
    try:
        new_capture.start_browser()
    except Exception as error:  # pragma: no cover - 取决于实时浏览器
        logger.warning(f'cloud_restart: failed to start the browser: {error}')
        return False
    return bool(new_capture.connected())


def wait_cloud_ready(task, time_out: int = 600) -> bool:
    """等到云鸣潮真正进入大世界。

    云游戏要经过「云游戏首页 → 进入游戏 → 排队/加载 → 登录/月卡 → 大世界」几段
    画面，期间点击会落在加载页上。``ensure_main`` 已经包含登录框、"进入游戏"
    按钮、月卡弹窗和断线重连的处理，这里只需要把 ``logged_in`` 复位，让它自动
    加长超时。``esc=False`` 避免在加载页按返回退回云游戏首页。
    """
    task.logged_in = False
    task.ensure_main(esc=False, time_out=time_out)
    return True


def restart_and_wait(task, *, wait_ready: bool = True, time_out: int = 600,
                     restart_browser_first: bool = True) -> bool:
    """重启（或刷新）云游戏页面并等待重新进入大世界。失败不抛异常。"""
    restarted = False
    if restart_browser_first:
        task.log_warning('cloud game error, restarting the browser and the task...',
                         notify=True)
        restarted = restart_browser(task)
        if not restarted:
            task.log_warning('browser restart unavailable, falling back to page reload')
    if not restarted:
        if not restart_browser_first:
            task.log_warning('cloud game error, reloading the page and the task...',
                             notify=True)
        restarted = reload_page(task)
    if not restarted:
        task.log_warning('could not restart or reload the cloud page, retrying the task anyway')

    task.sleep(PAGE_SETTLE_SECONDS)
    # 复位"已进入游戏"标记，让下一轮重新处理登录/进入游戏。
    task.logged_in = False
    try:
        task.next_frame()
    except _NEVER_RETRY:
        raise
    except Exception as error:  # pragma: no cover - 截屏可能短暂不可用
        task.log_warning(f'failed to grab a frame after restart: {error}')

    if wait_ready and not _is_stopped(task):
        try:
            wait_cloud_ready(task, time_out=time_out)
        except _NEVER_RETRY:
            raise
        except Exception as error:
            task.log_warning(f'waiting for the game after restart failed: {error}')
            return False
    return restarted


def run_with_cloud_restart(task, runner: Callable[[], object], *,
                           name: str | None = None,
                           max_restarts: int | None = None,
                           wait_ready: bool = True,
                           time_out: int = 600,
                           restart_browser_first: bool = True):
    """运行 ``runner``，出错时重启云游戏浏览器并从头重跑。

    ``runner`` 会运行多次，必须是幂等的完整流程（重新等待进入大世界后重新执行
    任务主体）。用户点停止等异常原样抛出；连续 ``REPEAT_ERROR_LIMIT`` 次同样的
    错误判定为无法自动恢复；超过次数上限后把最后一次异常抛出。
    """
    limit = _max_restarts(task, max_restarts)
    label = name or getattr(task, 'name', 'cloud task')
    restarts = 0
    last_signature = None
    repeated = 0

    while True:
        if _is_stopped(task):
            raise TaskDisabledException()
        try:
            return runner()
        except _NEVER_RETRY:
            raise
        except Exception as error:
            # 本地客户端沿用原有的错误处理，不做重启。
            if not is_cloud_game(task):
                raise

            restarts += 1
            task.log_error(f'{label} failed', error)

            signature = _error_signature(error)
            if signature == last_signature:
                repeated += 1
            else:
                last_signature = signature
                repeated = 1

            if repeated >= REPEAT_ERROR_LIMIT:
                task.log_error(f'{label} failed {repeated} times with the same error, '
                               f'giving up: {error}')
                task.info_set('Status', 'Failed')
                raise
            if restarts > limit:
                task.log_error(f'{label} still failed after {limit} restarts, stopping')
                task.info_set('Status', 'Failed')
                raise

            task.info_set('Status', f'restarting {restarts}/{limit}')
            restart_and_wait(task, wait_ready=wait_ready, time_out=time_out,
                             restart_browser_first=restart_browser_first)
