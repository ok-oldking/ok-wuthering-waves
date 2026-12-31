import os
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, Mock, patch

if os.name == 'nt':
    import launch_mcp as launcher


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

    def test_reuses_verified_listener(self):
        with patch('builtins.print'):
            self.ensure()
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
