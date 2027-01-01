"""Start or verify one Windows OK-WW MCP runtime for the specified game."""
import argparse
import asyncio
from contextlib import asynccontextmanager
import os
from pathlib import Path
import re
import subprocess
import sys
import time

import httpx2
import psutil
import win32api
import win32con
import win32event
import win32process
import win32security
from win32com.shell import shell, shellcon

ELEVATION_MISMATCH = 73


def _report_sdk_failure(stage, error, status=None):
    """Report typed evidence only. SDK messages, source text and paths may contain connection data."""
    if isinstance(error, BaseExceptionGroup):
        for child in error.exceptions:
            _report_sdk_failure(stage, child, status)
        return

    if isinstance(error, httpx2.HTTPStatusError):
        status = error.response.status_code
    if isinstance(error, (PermissionError, psutil.AccessDenied)) or getattr(error, 'winerror', None) == 5:
        reason = 'access_denied'
    elif status == 401:
        reason = 'authentication_failed'
    elif status == 403:
        reason = 'forbidden'
    else:
        reason = 'error'

    frame = error.__traceback__
    while frame and frame.tb_next:
        frame = frame.tb_next
    location = 'unknown'
    if frame:
        source = Path(frame.tb_frame.f_code.co_filename)
        name = source.name if source.suffix == '.py' and source.stem.isidentifier() else 'unknown'
        location = f'{name}:{frame.tb_lineno}'
    fields = f'type={type(error).__name__} source={location}'
    if isinstance(error, OSError):
        for key in ('winerror', 'errno'):
            value = getattr(error, key, None)
            if isinstance(value, int):
                fields += f' {key}={value}'
    if status is not None:
        fields += f' http={status}'
    print(f'MCP stage={stage} result=failed reason={reason} {fields}', file=sys.stderr)


def elevated(pid):
    process = win32api.OpenProcess(0x1000, False, pid)  # PROCESS_QUERY_LIMITED_INFORMATION
    token = win32security.OpenProcessToken(process, win32con.TOKEN_QUERY)
    return bool(win32security.GetTokenInformation(token, win32security.TokenElevation))


def consent_available():
    """Whether Windows can elevate a runas request made by this process.

    An elevated host can start its tools with a restricted copy of its own token. That copy is
    unelevated but keeps the Full type, so runas succeeds without consent and without elevation.
    """
    token = win32security.OpenProcessToken(win32api.GetCurrentProcess(), win32con.TOKEN_QUERY)
    return (bool(win32security.GetTokenInformation(token, win32security.TokenElevation))
            or win32security.GetTokenInformation(token, win32security.TokenElevationType)
            != win32security.TokenElevationTypeFull)


def discover(project, *, report_empty=True):
    try:
        from ok.core.mcp_server import discover_mcp_servers
        servers = discover_mcp_servers([project])
    except Exception as exc:
        _report_sdk_failure('discovery', exc)
        raise RuntimeError("MCP discovery failed.") from None
    if len(servers) > 1:
        raise RuntimeError("Multiple MCP servers. Resolve the conflict before continuing.")
    if servers or report_empty:
        print('MCP stage=discovery result=' + ('found' if servers else 'empty'), file=sys.stderr)
    return servers[0] if servers else None


def check_controllers(server):
    # Windows venv redirectors stay alive as parents of the serving interpreter.
    allowed = {os.getpid(), os.getppid()}
    if server:
        process = psutil.Process(server['pid'])
        allowed.update((process.pid, process.ppid()))
    for process in psutil.process_iter(['name']):
        name = (process.info['name'] or '').lower()
        if process.pid in allowed:
            continue
        if name.startswith(('ok-ww', 'ok_ww', 'pyappify')):
            raise RuntimeError(f"Possible controller PID {process.pid}")
        if name in ('python.exe', 'pythonw.exe'):
            try:
                args = process.cmdline()
            except psutil.NoSuchProcess:
                continue
            except psutil.AccessDenied:
                raise RuntimeError(f"Cannot rule out controller PID {process.pid}") from None
            if any(Path(a).name.lower() in ('ok', 'main.py', 'main_debug.py', 'launch_mcp.py') for a in args):
                raise RuntimeError(f"Possible controller PID {process.pid}")


def start(project, config, admin):
    if admin and not consent_available():
        raise RuntimeError("This host's restricted token cannot request Windows consent. MCP was not started. "
                           "Run the same command from a normal desktop terminal, then reuse that server here.")
    args = ['-B', '-X', 'utf8', str(Path(__file__).resolve()), '--serve', '--config', config]
    if admin:
        args.append('--require-admin')
    try:
        result = shell.ShellExecuteEx(
            # This CLI has no message loop. pywin32 311 names SEE_MASK_NOASYNC FLAG_DDEWAIT.
            fMask=shellcon.SEE_MASK_NOCLOSEPROCESS | shellcon.SEE_MASK_FLAG_DDEWAIT,
            lpVerb='runas' if admin else 'open',
            lpFile=sys.executable, lpParameters=subprocess.list2cmdline(args),
            lpDirectory=str(project), nShow=win32con.SW_HIDE)
    except win32api.error as exc:
        if exc.winerror == 1223:
            raise RuntimeError("Windows consent cancelled. No retry.") from None
        raise
    return result['hProcess']


def wait_ready(project, handle, timeout=35):
    root = win32process.GetProcessId(handle)
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if win32event.WaitForSingleObject(handle, 250) == win32event.WAIT_OBJECT_0:
            code = win32process.GetExitCodeProcess(handle)
            if code == ELEVATION_MISMATCH:
                raise RuntimeError("Windows did not provide the requested elevation. MCP was not started.")
            raise RuntimeError(f"MCP exited before readiness (exit {code})")
        server = discover(project, report_empty=False)
        if server:
            proc = psutil.Process(server['pid'])
            if root not in [proc.pid, *(p.pid for p in proc.parents())]:
                raise RuntimeError("Unexpected MCP owner. Refusing to attach.")
            return server
    raise RuntimeError(f"No ready listener for PID {root}. Check it before any further launch.")


@asynccontextmanager
async def _session(server):
    stage = 'transport'
    status = None

    async def record_status(response):
        # MCP 2.3 maps HTTP failures to generic JSON-RPC errors. Ignore GET streams and cleanup.
        nonlocal status
        if stage == 'initialize' and response.request.method == 'POST':
            status = response.status_code

    try:
        from mcp import ClientSession
        from mcp.client.streamable_http import streamable_http_client
        headers = {'Authorization': 'Bearer ' + server['token']}
        async with httpx2.AsyncClient(headers=headers, trust_env=False, timeout=10,
                                      event_hooks={'response': [record_status]}) as http, \
                streamable_http_client(server['url'], http_client=http) as (r, w), ClientSession(r, w) as client:
            stage = 'initialize'
            await client.initialize()
            stage = 'ready'
            print('MCP stage=initialize result=success', file=sys.stderr)
            yield client
    except Exception as exc:
        if stage == 'ready':
            raise  # The identity probe is separate from the SDK handshake.
        _report_sdk_failure(stage, exc, status)
        raise RuntimeError("MCP session setup failed.") from None


async def verify(server, config, game):
    async with _session(server) as client:
        async def call(name, **args):
            result = await client.call_tool(name, args)
            if result.is_error:
                raise RuntimeError(f"{name} unavailable. Check the active run before continuing.")
            return result.structured_content

        # Read-only probe. OK-Script rejects this if another job owns the executor.
        source = f"""import os, sys, win32process
from pathlib import Path
assert os.getpid() == {server['pid']}
assert Path.cwd().samefile({str(Path.cwd())!r}) and Path(sys.executable).samefile({sys.executable!r})
assert {config!r} in sys.argv and {config.split(':')[0]!r} in sys.modules
assert win32process.GetWindowThreadProcessId(self.executor.interaction.hwnd)[1] == {game}
True"""
        job = await call('run_code', source=source)
        while True:
            state = await call('get_run_status', run_id=job['run_id'])
            if state['state'] == 'succeeded' and state['result'] == 'True':
                return
            if state['state'] in ('failed', 'cancelled', 'succeeded'):
                raise RuntimeError(f"Runtime identity check failed. Inspect run {job['run_id']}.")
            await asyncio.sleep(.25)


def ensure(project, config, game):
    if psutil.Process(game).name().lower() != 'client-win64-shipping.exe':
        raise RuntimeError("Expected a Wuthering Waves game PID")
    admin = elevated(game)
    server = discover(project)
    check_controllers(server)
    if not server:
        server = wait_ready(project, start(project, config, admin))
        check_controllers(server)
    if not Path(server['project_directory']).samefile(project) or elevated(server['pid']) != admin:
        raise RuntimeError("MCP project or elevation mismatch. No replacement started.")
    # Only the canonical loopback endpoint and module:attribute may enter the confirmation line.
    if admin and (not re.fullmatch(r'http://127\.0\.0\.1:[0-9]{1,5}/mcp', server['url']) or
                  not re.fullmatch(r'[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*:[A-Za-z_]\w*', config, re.ASCII)):
        raise RuntimeError("Invalid MCP confirmation fields.")
    asyncio.run(asyncio.wait_for(verify(server, config, game), timeout=25))
    print("MCP runtime identity verified.", file=sys.stderr)
    return server['pid'], server['url'], admin


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project', type=Path, default=Path.cwd())
    parser.add_argument('--config', default='config:config')
    parser.add_argument('--game-pid', type=int)
    parser.add_argument('--serve', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--require-admin', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if not args.serve and not args.game_pid:
        parser.error('--game-pid is required')
    project = args.project.resolve(strict=True)
    module = args.config.partition(':')[0].split('.')
    if not all(part.isidentifier() for part in module) or not project.joinpath(*module).with_suffix('.py').is_file():
        parser.error('Expected a config module inside --project')
    os.chdir(project)
    if args.serve:
        if elevated(os.getpid()) != args.require_admin:
            return ELEVATION_MISMATCH
        if discover(project):
            return 1
        from ok.cli import main as ok_main
        sys.argv[1:] = ['mcp', '--config', args.config, '--port', '0']
        return ok_main()
    # Serialize concurrent requests across check, UAC and child startup.
    lock = win32event.CreateMutex(None, False, rf'Local\OK-WW-MCP-{args.game_pid}')
    if win32api.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
        raise RuntimeError("Another MCP launch check is in progress.")
    try:
        pid, url, admin = ensure(project, args.config, args.game_pid)
    finally:
        lock.Close()
    if admin:
        # Skyreach AdminMcp.Verified() consumes this exact stdout record after successful exit.
        print(f"Verified PID {pid} at {url} admin={admin} game={args.game_pid} config={args.config}", flush=True)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, OSError, psutil.Error, win32api.error) as exc:
        sys.exit(f"MCP launch stopped: {exc}")
    except ExceptionGroup:
        sys.exit("MCP verification failed. Check the existing listener and run status before proceeding.")
