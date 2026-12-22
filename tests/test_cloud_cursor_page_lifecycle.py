"""Page-level lifecycle test for the cloud cursor hide/revert scripts.

These tests drive the real ``HIDE_CURSOR_JS`` / ``REMOVE_CURSOR_JS`` in a real
headless browser and verify that after switching back from the cloud browser:

  - the MutationObserver is disconnected (its own style removal cannot
    re-install the injected style),
  - the retained readiness/lock listeners are detached,
  - the disabled state survives a reload, so the still-registered context
    init script does not bring ``cursor: none`` back,
  - the cursor is still visible after a DOM mutation and after a refresh.

Playwright and a browser are not part of the test dependencies, so the whole
module is skipped when Playwright is unavailable or no browser can be launched.
"""
import importlib.util
import socket
import sys
import threading
import types
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

PLAYWRIGHT_SPEC = importlib.util.find_spec('playwright')
HAS_PLAYWRIGHT = PLAYWRIGHT_SPEC is not None

PAGE_HTML = '''<!doctype html><html><head><title>cursor lifecycle</title></head>
<body><div id="game"></div></body></html>'''


def _load_cloud_input():
    spec = importlib.util.spec_from_file_location('_cloud_cursor_page_test',
                                                 ROOT / 'src' / 'cloud_input.py')
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class _BlankHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        body = PAGE_HTML.encode('utf-8')
        self.send_response(200)
        self.send_header('Content-Type', 'text/html; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *args):
        pass


@unittest.skipUnless(HAS_PLAYWRIGHT, 'playwright is not installed')
class CloudCursorPageLifecycleTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Stub the ``ok`` module the same way the mock unit tests do; this test
        # never touches the real framework.
        ok_mod = types.ModuleType('ok')
        logger_mock = types.SimpleNamespace(get_logger=lambda name: types.SimpleNamespace())
        ok_mod.Logger = logger_mock
        sys.modules['ok'] = ok_mod

        cls.ci = _load_cloud_input()

        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), _BlankHandler)
        cls.server.daemon_threads = True
        cls.server_thread = threading.Thread(target=cls.server.serve_forever,
                                             daemon=True)
        cls.server_thread.start()
        cls.base_url = 'http://127.0.0.1:%d/' % cls.server.server_address[1]

        from playwright.sync_api import sync_playwright
        cls.pw = sync_playwright().start()

        cls.browser = None
        last_exc = None
        for channel in ('msedge', 'chrome', None):
            try:
                kwargs = {'headless': True}
                if channel:
                    kwargs['channel'] = channel
                cls.browser = cls.pw.chromium.launch(**kwargs)
                break
            except Exception as exc:  # noqa: BLE001 - try the next channel
                last_exc = exc
        if cls.browser is None:
            cls.pw.stop()
            cls.server.shutdown()
            raise unittest.SkipTest('no browser could be launched: %s' % last_exc)

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, 'browser', None) is not None:
            cls.browser.close()
        if getattr(cls, 'pw', None) is not None:
            cls.pw.stop()
        if getattr(cls, 'server', None) is not None:
            cls.server.shutdown()
            cls.server.server_close()
        sys.modules.pop('ok', None)

    def setUp(self):
        self.context = self.browser.new_context()
        self.page = self.context.new_page()

    def tearDown(self):
        self.context.close()

    def _cursor(self, selector):
        return self.page.eval_on_selector(
            selector, 'el => getComputedStyle(el).cursor')

    def test_revert_stays_visible_after_dom_mutation_and_reload(self):
        # Register the hide script on the context once, mirroring production:
        # it runs on every navigation / reload.
        self.context.add_init_script(
            script='(%s)()' % self.ci.HIDE_CURSOR_JS)
        self.page.goto(self.base_url)
        self.page.wait_for_load_state('load')

        # Hide applied: style node present and cursor:none on the viewport nodes.
        self.assertTrue(
            self.page.evaluate(
                "!!document.getElementById('__okHideCursorStyle')"))
        self.assertEqual('none', self._cursor('html'))
        self.assertEqual('none', self._cursor('body'))

        # Switch back from the cloud device: run the revert script.
        self.page.evaluate(self.ci.REMOVE_CURSOR_JS)
        # Let any queued observer callbacks flush before asserting.
        self.page.wait_for_timeout(60)

        # Watcher and listeners are detached; guards are cleared.
        self.assertIsNone(
            self.page.evaluate('window.__okHideCursorObserver'))
        self.assertIsNone(
            self.page.evaluate('window.__okHideCursorHandlers'))
        self.assertFalse(
            self.page.evaluate('!!document.getElementById("__okHideCursorStyle")'))
        self.assertEqual('', self.page.evaluate(
            "document.body ? document.body.style.cursor : ''"))
        self.assertEqual(
            '1', self.page.evaluate(
                "localStorage.getItem('__okHideCursorDisabled')"))

        # Mutate the page (game UI rebuilds a node). A still-connected watcher
        # would fire install() and re-add the style; it must not come back.
        self.page.evaluate(
            "const d = document.createElement('div'); d.id = 'rebuild';"
            " document.body.appendChild(d);")
        self.page.wait_for_timeout(80)
        self.assertFalse(
            self.page.evaluate(
                "!!document.getElementById('__okHideCursorStyle')"))
        self.assertNotEqual('none', self._cursor('html'))
        self.assertNotEqual('none', self._cursor('body'))

        # Reload: the context init script runs again at document-start. The
        # persisted disabled flag must make it bail out; the cursor stays
        # visible after the refresh.
        self.page.reload()
        self.page.wait_for_load_state('load')
        self.assertFalse(
            self.page.evaluate(
                "!!document.getElementById('__okHideCursorStyle')"))
        self.assertNotEqual('none', self._cursor('html'))
        self.assertNotEqual('none', self._cursor('body'))

    def test_reapply_reinstalls_hide_and_clears_disabled_flag(self):
        self.context.add_init_script(
            script='(%s)()' % self.ci.HIDE_CURSOR_JS)
        self.page.goto(self.base_url)
        self.page.wait_for_load_state('load')

        self.page.evaluate(self.ci.REMOVE_CURSOR_JS)
        self.page.wait_for_timeout(60)

        # Selecting the browser device again re-applies the hide script; the
        # explicit apply path clears the persisted disabled flag first.
        self.page.evaluate(self.ci.CLEAR_DISABLED_JS)
        self.page.evaluate(self.ci.HIDE_CURSOR_JS)
        self.page.wait_for_timeout(60)
        self.assertTrue(
            self.page.evaluate(
                "!!document.getElementById('__okHideCursorStyle')"))
        self.assertEqual('none', self._cursor('html'))
        self.assertIsNone(
            self.page.evaluate(
                "localStorage.getItem('__okHideCursorDisabled')"))


if __name__ == '__main__':
    unittest.main()
