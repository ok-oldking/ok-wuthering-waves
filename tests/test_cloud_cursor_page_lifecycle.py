"""Offline page and device lifecycle on the framework browser loop."""
import asyncio
import importlib.util
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from ok import og
from ok.device.capture_methods.browser import BrowserCaptureMethod
from ok.device.interaction_methods.browser import BrowserInteraction
from src import cloud_input

PAGE = '<html><body style="cursor:crosshair"><video></video></body></html>'


@unittest.skipUnless(importlib.util.find_spec('playwright'), 'Playwright unavailable')
class CloudCursorPageLifecycleTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        from playwright.async_api import async_playwright, Error
        pw = await self.enterAsyncContext(async_playwright())
        for channel in ('msedge', 'chrome', None):
            try:
                browser = await pw.chromium.launch(channel=channel, headless=True)
                break
            except Error:
                continue
        else:
            self.skipTest('No Chromium browser available')
        self.addAsyncCleanup(browser.close)
        context = await browser.new_context()
        await context.route('**/*', lambda route: route.fulfill(content_type='text/html', body=PAGE))
        self.page = await context.new_page()
        await self.page.goto('https://game.invalid/')
        self.capture = BrowserCaptureMethod.__new__(BrowserCaptureMethod)
        self.capture.loop = asyncio.get_running_loop()
        self.capture.page = self.page
        self.manager = SimpleNamespace(capture_method=self.capture,
                                       get_preferred_device=lambda: {'device': 'browser'})
        self.settings = {}
        self.enterContext(patch.multiple(og, device_manager=self.manager,
                                         global_config=SimpleNamespace(get_config=lambda _: self.settings)))
        self.cursor = cloud_input.CloudCursor()

    async def sync(self):
        await asyncio.to_thread(self.cursor.sync)

    async def assert_cursor(self, expected):
        self.assertEqual(expected, await self.page.evaluate('getComputedStyle(document.body).cursor'))

    async def test_switch_away_after_capture_replacement(self):
        await self.sync()
        await self.assert_cursor('none')
        await self.page.evaluate('window.__okWWCursor.style.remove()')
        await self.assert_cursor('none')
        self.manager.capture_method = None
        self.manager.get_preferred_device = lambda: {'device': 'windows'}
        await self.sync()
        await self.assert_restored()

    async def assert_restored(self):
        await self.page.evaluate("""() => {
          document.body.append(document.createElement('canvas'));
          for (const e of ['DOMContentLoaded','readystatechange','pointerlockchange'])
            document.dispatchEvent(new Event(e));
        }""")
        await self.page.wait_for_timeout(60)
        self.assertFalse(await self.page.evaluate('!!window.__okWWCursor'))
        await self.assert_cursor('crosshair')
        await self.page.reload()
        await self.assert_cursor('crosshair')
        await self.page.goto('https://other.invalid/')
        await self.assert_cursor('crosshair')

    async def test_runtime_disable_reenable_navigation_and_exit(self):
        await self.sync()
        await self.assert_cursor('none')
        self.settings[cloud_input.KEY_HIDE_CURSOR] = False
        await self.sync()
        await self.assert_restored()
        self.settings[cloud_input.KEY_HIDE_CURSOR] = True
        await self.sync()
        await self.assert_cursor('none')
        await self.page.reload()
        await self.sync()
        await self.assert_cursor('none')
        exit_event = SimpleNamespace(wait=lambda timeout: True)
        await asyncio.to_thread(self.cursor.watch, exit_event)
        await self.assert_restored()

    async def test_middle_click_cancellation_keeps_coordinates_and_releases(self):
        await self.page.mouse.move(27, 36)
        await self.page.evaluate('''() => {
          window.events = [];
          for (const e of ['mousemove','mousedown','mouseup'])
            document.addEventListener(e, ev => events.push([e, ev.button, ev.clientX, ev.clientY]));
        }''')
        task = BrowserInteraction(self.capture)

        def cancel(seconds):
            raise RuntimeError('stopped')

        task.sleep = cancel
        with self.assertRaisesRegex(RuntimeError, 'stopped'):
            await asyncio.to_thread(cloud_input.middle_click_in_place, task)
        self.assertEqual([['mousedown', 1, 27, 36], ['mouseup', 1, 27, 36]],
                         await self.page.evaluate('window.events'))
