import unittest
from types import SimpleNamespace
from unittest.mock import patch

from src.cloud_window import (CloudWindowFitter, InvalidWindowMeasurement, MAX_MEASUREMENT_FAILURES,
                              find_cloud_window, window_adjustment)


class TestCloudWindow(unittest.TestCase):
    def test_measured_browser_chrome(self):
        result = window_adjustment(
            (-8, 0, 1912, 1080), (0, 0), (1904, 1072), (0, 87),
            (1920, 1080), (0, 0, 1920, 1200))
        self.assertEqual(result, (-8, 0, 1936, 1175))

    def test_browser_chrome_can_extend_above_screen(self):
        result = window_adjustment(
            (-8, 0, 1912, 1080), (0, 0), (1904, 1072), (0, 87),
            (1920, 1080), (0, 0, 1920, 1080))
        self.assertEqual(result, (-8, -87, 1936, 1175))

    def test_different_chrome_dimensions_and_secondary_monitor(self):
        result = window_adjustment(
            (-1800, 100, -100, 1100), (-1792, 130), (1684, 962), (-1792, 240),
            (1600, 900), (-1920, 0, 0, 1440))
        self.assertEqual(result, (-1800, 100, 1700, 1048))

    def test_already_fits(self):
        self.assertIsNone(window_adjustment(
            (0, 0, 1800, 1100), (8, 30), (1784, 1062), (8, 120),
            (1600, 900), (0, 0, 1920, 1200)))

    def test_invalid_measurement_and_oversized_viewport(self):
        with self.assertRaises(InvalidWindowMeasurement):
            window_adjustment((0, 0, 100, 100), (0, 0), (0, 100), (0, 10),
                              (1280, 720), (0, 0, 1920, 1080))
        self.assertIsNone(window_adjustment(
            (0, 0, 1280, 720), (0, 0), (1264, 712), (0, 87),
            (1920, 1080), (0, 0, 1366, 768)))

    def test_fits_and_verifies_once_without_overriding_manual_resize(self):
        capture = SimpleNamespace(browser=SimpleNamespace(_process=SimpleNamespace(pid=10)))
        fitter = CloudWindowFitter()
        with patch('src.cloud_window.find_cloud_window', return_value=(20, (0, 87))), \
                patch('src.cloud_window.adjust_cloud_window', return_value=True) as adjust, \
                patch('src.cloud_window.measure_cloud_window', return_value=None) as measure:
            for _ in range(5):
                fitter.check(capture)
            adjust.assert_called_once()
            measure.assert_called_once()
            capture.browser._process = SimpleNamespace(pid=10)
            fitter.check(capture)
            self.assertEqual(adjust.call_count, 2)

    def test_already_fitted_window_is_left_alone(self):
        capture = SimpleNamespace(browser=SimpleNamespace(_process=SimpleNamespace(pid=10)))
        fitter = CloudWindowFitter()
        with patch('src.cloud_window.find_cloud_window', return_value=(20, (0, 87))), \
                patch('src.cloud_window.adjust_cloud_window', return_value=False) as adjust:
            fitter.check(capture)
            fitter.check(capture)
            adjust.assert_called_once()

    def test_invalid_first_measurement_retries_then_verifies_without_overriding_resize(self):
        capture = SimpleNamespace(browser=SimpleNamespace(_process=SimpleNamespace(pid=10)))
        fitter = CloudWindowFitter()
        sizes = iter([(0, 100), (1904, 1072)])

        def adjust_window(*args):
            adjustment = window_adjustment(
                (-8, 0, 1912, 1080), (0, 0), next(sizes), (0, 87),
                (1920, 1080), (0, 0, 1920, 1200))
            return adjustment is not None

        with patch('src.cloud_window.find_cloud_window', return_value=(20, (0, 87))), \
                patch('src.cloud_window.adjust_cloud_window', side_effect=adjust_window) as adjust, \
                patch('src.cloud_window.measure_cloud_window', return_value=None) as verify:
            fitter.check(capture)
            self.assertFalse(fitter.completed)
            fitter.check(capture)
            fitter.check(capture)
            fitter.check(capture)
            self.assertEqual(adjust.call_count, 2)
            verify.assert_called_once()
            self.assertIn((10, 20), fitter.completed)

    def test_measurement_failures_are_bounded_including_verification(self):
        capture = SimpleNamespace(browser=SimpleNamespace(_process=SimpleNamespace(pid=10)))
        fitter = CloudWindowFitter()
        with patch('src.cloud_window.find_cloud_window', return_value=(20, (0, 87))), \
                patch('src.cloud_window.adjust_cloud_window', return_value=True) as adjust, \
                patch('src.cloud_window.measure_cloud_window', side_effect=InvalidWindowMeasurement) as verify:
            for _ in range(MAX_MEASUREMENT_FAILURES + 3):
                fitter.check(capture)
            adjust.assert_called_once()
            self.assertEqual(verify.call_count, MAX_MEASUREMENT_FAILURES)
            self.assertFalse(fitter.completed)

    def test_window_selection_uses_capture_handle_and_rejects_ambiguous_fallback(self):
        process = SimpleNamespace(pid=10, poll=lambda: None)
        capture = SimpleNamespace(browser=SimpleNamespace(_process=process), hwnd=1, connected=lambda: True)
        gui = SimpleNamespace(
            IsWindow=lambda h: h in (1, 2, 3), IsWindowVisible=lambda h: True,
            GetClassName=lambda h: 'Chrome_WidgetWin_1' if h < 10 else 'Chrome_RenderWidgetHostHWND',
            IsIconic=lambda h: False, GetWindowPlacement=lambda h: (0, 1),
            EnumWindows=lambda callback, _: [callback(h, None) for h in (1, 2, 3)],
            EnumChildWindows=lambda h, callback, _: callback(h + 10, None),
            GetClientRect=lambda h: (0, 0, h * 100, 100),
            ClientToScreen=lambda h, point: (h, 0))
        process_api = SimpleNamespace(GetWindowThreadProcessId=lambda h: (0, 99 if h == 3 else 10))
        con = SimpleNamespace(SW_SHOWMAXIMIZED=3)
        with patch.dict('sys.modules', win32gui=gui, win32process=process_api, win32con=con):
            self.assertEqual(find_cloud_window(capture), (1, (11, 0)))
            capture.hwnd = 3
            self.assertIsNone(find_cloud_window(capture))
            gui.IsWindow = lambda h: h in (1, 3)
            self.assertEqual(find_cloud_window(capture), (1, (11, 0)))
