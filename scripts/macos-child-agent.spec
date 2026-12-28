# Lightweight standalone macOS Child Session agent for the secondary user (e.g. wwbot).
# Only bundles ScreenCaptureKit + Quartz + numpy; all OCR, Qt UI, and tasks run on the host.
import os
from pathlib import Path
from PyInstaller.utils.hooks import collect_submodules

project = Path(os.environ["OKWW_PROJECT"]).resolve()
framework = project.parent / "ok-script"
entry = framework / "ok" / "child_session" / "macos_agent.py"
codesign_id = os.environ.get("OKWW_CODESIGN_IDENTITY", "-")
bundle_id = os.environ.get("OKWW_AGENT_BUNDLE_ID", "org.okww.macos.childagent")

hidden = [
    "ok.child_session.protocol",
    "ok.child_session.macos_agent",
    "ScreenCaptureKit",
    "Quartz",
    "ApplicationServices",
    "AppKit",
    "Foundation",
    "CoreMedia",
    "dispatch",
]
for namespace in (
    "ok.device.window_target",
    "ok.device.services",
    "ok.device.capture_methods",
    "ok.device.interaction_methods",
):
    hidden += collect_submodules(namespace)

a = Analysis(
    [str(entry)],
    pathex=[str(project), str(framework)],
    binaries=[],
    datas=[],
    hiddenimports=hidden,
    excludes=[
        "tkinter",
        "matplotlib",
        "pytest",
        "pip",
        "PySide6",
        "shiboken6",
        "openvino",
        "onnxocr",
        "onnxruntime",
        "scipy",
        "ok.ui",
        "ok.core.mcp_server",
        "ok.core.mcp_runner",
        "mcp",
    ],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="OKWWChildAgent",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    target_arch="arm64",
    codesign_identity=codesign_id,
    entitlements_file=str(project / "scripts/macos-session-entitlements.plist"),
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="OKWWChildAgent")
app = BUNDLE(
    coll,
    name="OK-WW 独立会话代理.app",
    bundle_identifier=bundle_id,
    version="0.4.0",
    codesign_identity=codesign_id,
    entitlements_file=str(project / "scripts/macos-session-entitlements.plist"),
    info_plist={
        "CFBundleDisplayName": "OK-WW 独立会话代理",
        "CFBundleShortVersionString": "0.4.0",
        "CFBundleVersion": "40",
        "LSMinimumSystemVersion": "15.0",
        "LSUIElement": True,
        "NSHighResolutionCapable": True,
        "LSMultipleInstancesProhibited": True,
        "NSScreenCaptureDescription": "捕获副桌面中的《鸣潮》窗口并传回主桌面官方 OK-WW。",
        "NSAppleEventsUsageDescription": "在副桌面中协助激活与启动《鸣潮》。",
    },
)
