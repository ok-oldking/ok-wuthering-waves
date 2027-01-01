from io import StringIO
import json
import os
from pathlib import Path
import re
import traceback
import unittest
from unittest.mock import AsyncMock, Mock, patch

if os.name == 'nt':
    import launch_mcp as launcher


# Consumer contract from Skyreach.Core/Chat/AdminMcp.cs, Verified() and LaunchAsync().
# Keep this independent of the producer. Skyreach reads both streams, then checks the
# requested game/config and independently queries the reported process's elevation.
SKYREACH_VERIFIED = re.compile(
    r'^Verified PID (\d{1,9}) at (http://127\.0\.0\.1:\d{1,5}/mcp) admin=True game=(\d{1,9}) config=(\S+)\r?$',
    re.MULTILINE)


def skyreach_accepts(text, game, config, elevated):
    match = SKYREACH_VERIFIED.search(text)
    return bool(match and match[3] == str(game) and match[4] == config and elevated(int(match[1])))


@unittest.skipUnless(os.name == 'nt', 'Windows MCP launcher')
class TestMcpLaunch(unittest.TestCase):
    def setUp(self):
        self.project = Path.cwd()
        self.server = dict(project_directory=str(self.project), pid=22, url='http://127.0.0.1:1234/mcp')
        for name in ('discover', 'check_controllers', 'elevated', 'verify', 'start', 'wait_ready'):
            setattr(self, name, self.enterContext(patch.object(launcher, name)))
        self.process = self.enterContext(patch.object(launcher.psutil, 'Process'))
        self.process.return_value.name.return_value = 'Client-Win64-Shipping.exe'
        self.discover.return_value = self.server
        self.elevated.return_value = True
        self.wait_ready.return_value = self.server

    def ensure(self):
        launcher.ensure(self.project, 'config:config', 11)

    def run_cli(self, config='config:config'):
        with patch('sys.argv', ['launch_mcp.py', '--game-pid', '11', '--config', config]), \
                patch.object(launcher.win32event, 'CreateMutex'), \
                patch.object(launcher.win32api, 'GetLastError', return_value=0), \
                patch.object(launcher.os, 'chdir'):
            launcher.main()

    def test_skyreach_confirmation_contract(self):
        self.server['token'] = 'private-key'
        with patch('sys.stdout', new_callable=StringIO) as output, \
                patch('sys.stderr', new_callable=StringIO) as diagnostics:
            self.run_cli('config:test_config')
        line = output.getvalue()
        self.assertEqual(line, 'Verified PID 22 at http://127.0.0.1:1234/mcp admin=True game=11 config=config:test_config\n')
        self.assertIn('identity verified', diagnostics.getvalue())
        self.assertNotIn(self.server['url'], diagnostics.getvalue())
        self.assertNotIn('private-key', line + diagnostics.getvalue())
        self.assertNotIn('Verified PID', diagnostics.getvalue())
        text = (diagnostics.getvalue() + line).replace('\n', '\r\n')
        self.assertTrue(skyreach_accepts(text, 11, 'config:test_config', lambda pid: pid == 22))
        self.assertFalse(skyreach_accepts(text, 12, 'config:test_config', lambda _: True))
        self.assertFalse(skyreach_accepts(text, 11, 'config:config', lambda _: True))
        self.assertFalse(skyreach_accepts(text, 11, 'config:test_config', lambda _: False))
        self.verify.assert_awaited_once_with(self.server, 'config:test_config', 11)

    def test_invalid_confirmation_fields_stay_private(self):
        endpoint = self.server['url']
        for url, config in ((endpoint + '?private-key', 'config:config'),
                            (endpoint, 'config:config\nprivate-value')):
            with self.subTest(config=config), patch('sys.stdout', new_callable=StringIO) as output, \
                    patch('sys.stderr', new_callable=StringIO) as diagnostics:
                self.server['url'] = url
                with self.assertRaisesRegex(RuntimeError, 'confirmation fields') as caught:
                    self.run_cli(config)
                self.assertEqual(output.getvalue(), '')
                self.assertNotIn('private-', str(caught.exception) + diagnostics.getvalue())
        self.verify.assert_not_called()

    def test_no_admin_confirmation_for_unelevated_pair(self):
        self.elevated.return_value = False
        with patch('sys.stdout', new_callable=StringIO) as output:
            self.run_cli()
        self.assertIsNone(SKYREACH_VERIFIED.search(output.getvalue()))
        self.assertNotIn(self.server['url'], output.getvalue())

    def test_no_confirmation_if_verification_fails(self):
        self.verify.side_effect = RuntimeError('identity mismatch')
        with patch('sys.stdout', new_callable=StringIO) as output, self.assertRaisesRegex(RuntimeError, 'identity'):
            self.run_cli()
        self.assertEqual(output.getvalue(), '')

    def test_reuses_verified_listener(self):
        with patch('sys.stdout', new_callable=StringIO) as output:
            self.ensure()
        self.assertNotIn(self.server['url'], output.getvalue())
        self.start.assert_not_called()
        self.verify.assert_awaited_once_with(self.server, 'config:config', 11)

    def test_no_fallback_on_probe_failure(self):
        self.verify.side_effect = TimeoutError
        with self.assertRaises(TimeoutError):
            self.ensure()
        self.start.assert_not_called()

    def test_competing_controller(self):
        self.discover.return_value = None
        self.check_controllers.side_effect = RuntimeError
        with self.assertRaises(RuntimeError):
            self.ensure()
        self.start.assert_not_called()

    def test_checks_serving_child_elevation(self):
        self.discover.return_value = None
        self.elevated.side_effect = [True, False]
        with self.assertRaisesRegex(RuntimeError, 'mismatch'):
            self.ensure()
        self.start.assert_called_once_with(self.project, 'config:config', True)
        self.elevated.assert_called_with(22)
        self.verify.assert_not_called()

    def test_mismatch_on_reuse(self):
        self.elevated.side_effect = [True, False]
        with self.assertRaisesRegex(RuntimeError, 'mismatch'):
            self.ensure()
        self.start.assert_not_called()

    def test_unelevated_bootstrap_stops_before_mcp(self):
        self.elevated.return_value = False
        with patch('sys.argv', ['launch_mcp.py', '--serve', '--require-admin']):
            self.assertEqual(launcher.main(), launcher.ELEVATION_MISMATCH)
        self.discover.assert_not_called()


@unittest.skipUnless(os.name == 'nt', 'Windows MCP launcher')
class TestSdkDiagnostics(unittest.TestCase):
    def setUp(self):
        self.stderr = self.enterContext(patch('sys.stderr', new_callable=StringIO))
        self.server = dict(url='https://private-host.invalid/private-route', token='private-key')

    def tearDown(self):
        self.assertNotIn('private-', self.stderr.getvalue())

    def test_discovery_empty_and_found(self):
        with patch('ok.core.mcp_server.discover_mcp_servers', side_effect=[[], [], [self.server]]):
            self.assertIsNone(launcher.discover(Path.cwd()))
            self.assertIsNone(launcher.discover(Path.cwd(), report_empty=False))
            self.assertIs(launcher.discover(Path.cwd()), self.server)
        self.assertEqual(self.stderr.getvalue().splitlines(), [
            'MCP stage=discovery result=empty', 'MCP stage=discovery result=found'])

    def test_discovery_directory_failures(self):
        def fail(pattern):
            raise error

        # Let the installed SDK reach directory enumeration, with no access to real records.
        path = self.enterContext(patch('ok.core.mcp_server.Path'))
        directory = (path.return_value / 'unused').resolve.return_value
        (directory / 'unused').glob = fail
        for error, reason in ((FileNotFoundError('private-path'), 'error'),
                              (PermissionError(13, 'private-message', 'private-path', 5), 'access_denied')):
            with self.subTest(error=type(error).__name__):
                with self.assertRaises(RuntimeError) as caught:
                    launcher.discover(Path.cwd())
                line = self.stderr.getvalue().splitlines()[-1]
                self.assertIn(f'stage=discovery result=failed reason={reason} type={type(error).__name__}', line)
                self.assertIn(f'source=TestMcpLaunch.py:{fail.__code__.co_firstlineno + 1}', line)
                if isinstance(error, PermissionError):
                    self.assertIn('winerror=5', line)
                self.assertNotIn('private-', ''.join(traceback.format_exception(caught.exception)))

    def test_transport_denied_before_initialize(self):
        with patch.object(launcher.httpx2, 'AsyncClient', side_effect=PermissionError('private-path')):
            with self.assertRaises(RuntimeError):
                launcher.asyncio.run(launcher.verify(self.server, 'config:config', 11))
        self.assertIn('stage=transport result=failed reason=access_denied', self.stderr.getvalue())
        self.assertNotIn('initialize', self.stderr.getvalue())

    def handshake(self, status, rpc_error=False):
        # Exercise the installed SDK's response handling without a listener, files or real credentials.
        http = launcher.httpx2
        client = http.AsyncClient

        def respond(request):
            if status != 200:
                return http.Response(status, text='private-response')
            message = json.loads(request.content)
            if message['method'] == 'notifications/initialized':
                return http.Response(202)
            self.assertEqual(message['method'], 'initialize')
            if rpc_error:
                return http.Response(200, json={
                    'jsonrpc': '2.0', 'id': message['id'],
                    'error': {'code': -32603, 'message': 'private-response 401 Unauthorized'}})
            return http.Response(200, json={
                'jsonrpc': '2.0', 'id': message['id'],
                'result': {'protocolVersion': message['params']['protocolVersion'], 'capabilities': {},
                           'serverInfo': {'name': 'private-server', 'version': '1'}}})

        async def initialize():
            async with launcher._session(self.server):
                pass

        with patch.object(http, 'AsyncClient', lambda **kw: client(transport=http.MockTransport(respond), **kw)):
            launcher.asyncio.run(launcher.asyncio.wait_for(initialize(), timeout=5))

    def test_sdk_handshake_success(self):
        self.handshake(200)
        self.assertEqual(self.stderr.getvalue().strip(), 'MCP stage=initialize result=success')

    def test_sdk_distinguishes_http_failures(self):
        for status, reason in ((401, 'authentication_failed'), (403, 'forbidden'), (500, 'error')):
            with self.subTest(status=status):
                with self.assertRaises(RuntimeError) as caught:
                    self.handshake(status)
                line = self.stderr.getvalue().splitlines()[-1]
                self.assertIn(f'stage=initialize result=failed reason={reason} type=MCPError', line)
                self.assertRegex(line, r'source=\w+\.py:\d+')
                self.assertIn(f'http={status}', line)
                self.assertNotIn('private-', ''.join(traceback.format_exception(caught.exception)))

    def test_rpc_message_is_not_authentication_evidence(self):
        with self.assertRaises(RuntimeError):
            self.handshake(200, rpc_error=True)
        self.assertIn('stage=initialize result=failed reason=error type=MCPError', self.stderr.getvalue())
        self.assertIn('http=200', self.stderr.getvalue())

    def test_probe_failure_does_not_relabel_handshake(self):
        async def probe():
            async with launcher._session(self.server):
                raise RuntimeError('probe failed')

        with patch('mcp.client.streamable_http.streamable_http_client') as transport, \
                patch('mcp.ClientSession') as session:
            transport.return_value.__aenter__.return_value = (None, None)
            session.return_value.__aenter__.return_value.initialize = AsyncMock()
            with self.assertRaisesRegex(RuntimeError, 'probe failed'):
                launcher.asyncio.run(probe())
        self.assertEqual(self.stderr.getvalue().strip(), 'MCP stage=initialize result=success')


@unittest.skipUnless(os.name == 'nt', 'Windows MCP launcher')
class TestWindowsLaunch(unittest.TestCase):
    def setUp(self):
        # The test host itself may have a restricted token.
        self.consent = self.enterContext(patch.object(launcher, 'consent_available', return_value=True))

    def test_restricted_host_stops_before_runas(self):
        self.consent.return_value = False
        with patch.object(launcher.shell, 'ShellExecuteEx') as execute:
            with self.assertRaisesRegex(RuntimeError, 'restricted token'):
                launcher.start(Path.cwd(), 'config:config', True)
            execute.assert_not_called()
            launcher.start(Path.cwd(), 'config:config', False)
            execute.assert_called_once()

    def test_synchronous_launch_retains_process_handle(self):
        for admin, verb in ((True, 'runas'), (False, 'open')):
            with self.subTest(verb=verb), patch.object(launcher.shell, 'ShellExecuteEx') as execute:
                handle = object()
                execute.return_value = {'hProcess': handle}
                self.assertIs(launcher.start(Path.cwd(), 'config:config', admin), handle)
                execute.assert_called_once()
                self.assertEqual(execute.call_args.kwargs['fMask'], 0x140)
                self.assertEqual(execute.call_args.kwargs['lpVerb'], verb)

    def test_readiness_waits_for_identity_probe(self):
        server = dict(pid=22, url='http://127.0.0.1:1234/mcp', token='test-only')
        with patch('mcp.client.streamable_http.streamable_http_client') as transport, \
                patch('mcp.ClientSession') as session, patch('asyncio.sleep', new_callable=AsyncMock):
            transport.return_value.__aenter__.return_value = (None, None)
            client = session.return_value.__aenter__.return_value
            client.initialize = AsyncMock()
            client.call_tool = AsyncMock(side_effect=[
                Mock(is_error=False, structured_content=data) for data in (
                    {'run_id': 'probe'}, {'state': 'running'}, {'state': 'succeeded', 'result': 'True'},
                    {'run_id': 'wrong-game'}, {'state': 'failed'},
                )])
            launcher.asyncio.run(launcher.verify(server, 'config:config', 11))
            self.assertEqual(client.call_tool.await_count, 3)
            with self.assertRaisesRegex(RuntimeError, 'wrong-game'):
                launcher.asyncio.run(launcher.verify(server, 'config:config', 12))

    def test_bootstrap_refusal_is_terminal(self):
        with patch.object(launcher.win32process, 'GetProcessId', return_value=10), \
                patch.object(launcher.win32event, 'WaitForSingleObject', return_value=0), \
                patch.object(launcher.win32process, 'GetExitCodeProcess', return_value=launcher.ELEVATION_MISMATCH), \
                patch.object(launcher, 'discover') as discover:
            with self.assertRaisesRegex(RuntimeError, 'not started'):
                launcher.wait_ready(Path.cwd(), None)
            discover.assert_not_called()

    def test_cancel_once(self):
        error = launcher.win32api.error(1223, 'ShellExecuteEx', 'cancelled')
        with patch.object(launcher.shell, 'ShellExecuteEx', side_effect=error) as execute:
            with self.assertRaisesRegex(RuntimeError, 'cancelled'):
                launcher.start(Path.cwd(), 'config:config', True)
            execute.assert_called_once()
            self.assertEqual(execute.call_args.kwargs['lpVerb'], 'runas')
            self.assertEqual(execute.call_args.kwargs['nShow'], 0)

    def test_listener_must_belong_to_launched_process(self):
        with patch.object(launcher.win32process, 'GetProcessId', return_value=10), \
                patch.object(launcher.win32event, 'WaitForSingleObject', return_value=258), \
                patch.object(launcher, 'discover', side_effect=[None, {'pid': 11}, {'pid': 11}]), \
                patch.object(launcher.psutil, 'Process') as process:
            process.return_value.pid = 11
            process.return_value.parents.return_value = [Mock(pid=10)]
            self.assertEqual(launcher.wait_ready(Path.cwd(), None)['pid'], 11)
            process.return_value.parents.return_value = []
            with self.assertRaisesRegex(RuntimeError, 'Unexpected'):
                launcher.wait_ready(Path.cwd(), None)
            with self.assertRaisesRegex(RuntimeError, 'No ready listener'):
                launcher.wait_ready(Path.cwd(), None, timeout=0)


@unittest.skipUnless(os.name == 'nt', 'Windows MCP launcher')
class TestConsentAvailable(unittest.TestCase):
    def test_token_types(self):
        security = launcher.win32security
        for elevated, kind, expected in (
                (0, security.TokenElevationTypeLimited, True),
                (0, security.TokenElevationTypeDefault, True),
                (1, security.TokenElevationTypeFull, True),
                (0, security.TokenElevationTypeFull, False)):
            values = {security.TokenElevation: elevated, security.TokenElevationType: kind}
            with self.subTest(elevated=elevated, kind=kind), \
                    patch.object(security, 'GetTokenInformation', side_effect=lambda _, info: values[info]):
                self.assertIs(launcher.consent_available(), expected)
