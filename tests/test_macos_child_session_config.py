"""Regression tests for macOS Child Session configuration and Win32 guards."""

from __future__ import annotations

import sys

import config as app_config
from src.task.MouseResetTask import MouseResetTask


def test_apply_macos_config_preserves_child_session_and_official_tasks():
    base = {
        'windows': {'exe': 'Client-Win64-Shipping.exe'},
        'browser': {'url': 'https://example.com'},
        'adb': {'packages': ['com.kurogame.mingchao']},
        'update_pyappify': {'to_version': '1.0.0'},
        'child_session': {'resolution': (1920, 1080), 'nick': 'Wuthering Waves (Child Session)'},
        'ocr': {'lib': 'onnxocr', 'params': {'use_openvino': True, 'use_npu': True}},
        'supported_resolution': {'ratio': '16:9', 'resize_to': [(1920, 1080)]},
        'onetime_tasks': [
            ['src.task.DailyTask', 'DailyTask'],
            ['src.task.NightmareNestTask', 'NightmareNestTask'],
            ['src.task.MultiAccountDailyTask', 'MultiAccountDailyTask'],
            ['src.task.MultiAccountConfigTask', 'MultiAccountConfigTask'],
        ],
    }
    adapted = app_config._apply_macos_config(base)
    assert 'child_session' in adapted
    assert 'macos' in adapted
    assert 'com.kurogame.mingchao' in adapted['macos']['bundle_identifiers']
    assert 'com.kurogame.wutheringwaves' in adapted['macos']['bundle_identifiers']
    for removed in ('windows', 'browser', 'adb', 'update_pyappify'):
        assert removed not in adapted
    assert adapted['ocr']['params']['use_npu'] is False
    assert adapted['supported_resolution']['resize_to'] == []
    task_names = [entry[1] for entry in adapted['onetime_tasks']]
    assert task_names == ['DailyTask', 'NightmareNestTask']


def test_mouse_reset_task_is_disabled_on_macos(monkeypatch):
    monkeypatch.setattr(sys, 'platform', 'darwin')
    task = MouseResetTask.__new__(MouseResetTask)
    task._enabled = True
    # Must be a clean no-op without touching win32api.
    assert task.run() is None
    assert task.mouse_reset() is None
