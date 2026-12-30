"""Regression tests for macOS Child Session configuration and Win32 guards."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import re
import sys

import config as app_config
from src.task.MouseResetTask import MouseResetTask


def _load_config_for_platform(monkeypatch, platform_name: str) -> dict:
    """Load config.py fresh under a simulated sys.platform without mutating app_config."""
    monkeypatch.setattr(sys, 'platform', platform_name)
    config_path = Path(app_config.__file__).resolve()
    spec = importlib.util.spec_from_file_location(f'_test_config_{platform_name}', config_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.config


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


def test_windows_config_still_loads_multi_account_tasks(monkeypatch):
    win_cfg = _load_config_for_platform(monkeypatch, 'win32')
    assert 'windows' in win_cfg
    assert 'browser' in win_cfg
    assert 'macos' not in win_cfg
    task_names = [entry[1] for entry in win_cfg['onetime_tasks']]
    assert 'MultiAccountDailyTask' in task_names
    assert 'MultiAccountConfigTask' in task_names
    assert 'DailyTask' in task_names


def test_macos_window_matching_covers_cn_and_global_clients(monkeypatch):
    mac_cfg = _load_config_for_platform(monkeypatch, 'darwin')
    macos = mac_cfg['macos']
    bundles = set(macos['bundle_identifiers'])
    names = set(macos['application_names'])
    patterns = [re.compile(p) for p in macos['title_patterns']]

    assert {'com.kurogame.mingchao', 'com.kurogame.wutheringwaves'} <= bundles
    assert {'鸣潮', '鳴潮', 'Wuthering Waves'} <= names

    for valid_title in ('鸣潮', '鸣潮  ', '鳴潮', 'Wuthering Waves', 'Wuthering Waves 2.4'):
        assert any(p.search(valid_title) for p in patterns), f'should match {valid_title!r}'
    for unrelated_title in ('Safari', 'Finder', 'Notes', 'WutheringWavesWiki'):
        assert not any(p.search(unrelated_title) for p in patterns), f'should reject {unrelated_title!r}'

    # When ok-script's macOS window selector is present (#175), exercise full candidate matching.
    try:
        from ok.device.window_target.base import WindowCandidate, WindowCoordinateSpace, WindowGeometry
        from ok.device.window_target.selection import (
            WindowMatchHints,
            WindowSelectionStatus,
            select_window_candidate,
        )
    except ImportError:
        return

    hints = WindowMatchHints.from_mapping(macos)
    geom = WindowGeometry(0, 0, 1920, 1080, WindowCoordinateSpace.MACOS_GLOBAL_LOGICAL_POINTS)
    distractor = WindowCandidate(
        process_id=100,
        window_id=10,
        bundle_identifier='com.apple.Safari',
        application_name='Safari',
        title='Safari',
        layer=0,
        outer_geometry=geom,
    )
    cn_client = WindowCandidate(
        process_id=200,
        window_id=20,
        bundle_identifier='com.kurogame.mingchao',
        application_name='鸣潮',
        title='鸣潮',
        layer=0,
        outer_geometry=geom,
    )
    global_client = WindowCandidate(
        process_id=300,
        window_id=30,
        bundle_identifier='com.kurogame.wutheringwaves',
        application_name='Wuthering Waves',
        title='Wuthering Waves',
        layer=0,
        outer_geometry=geom,
    )

    cn_res = select_window_candidate([distractor, cn_client], hints)
    assert cn_res.status is WindowSelectionStatus.SELECTED
    assert cn_res.selected is cn_client

    global_res = select_window_candidate([distractor, global_client], hints)
    assert global_res.status is WindowSelectionStatus.SELECTED
    assert global_res.selected is global_client


def test_mouse_reset_task_is_disabled_on_macos(monkeypatch):
    monkeypatch.setattr(sys, 'platform', 'darwin')
    task = MouseResetTask.__new__(MouseResetTask)
    task._enabled = True
    # Must be a clean no-op without touching win32api.
    assert task.run() is None
    assert task.mouse_reset() is None
