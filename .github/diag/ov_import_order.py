"""Does loading Qt (with its own msvcp140.dll) before OpenVINO break OCR? One subprocess per variant."""
import subprocess, sys, tempfile

PIPELINE = open(".github/diag/ocr_pipeline_test.py", encoding="utf-8").read()
SHOW_RUNTIME = r'''
import ctypes, ctypes.wintypes as w
k = ctypes.WinDLL("kernel32"); k.GetModuleHandleW.restype = w.HMODULE; k.GetModuleHandleW.argtypes = [w.LPCWSTR]; h = k.GetModuleHandleW("msvcp140.dll"); buf = ctypes.create_unicode_buffer(260)
k.GetModuleFileNameW(w.HMODULE(h), buf, 260); print("RUNTIME msvcp140 =", buf.value or "not loaded", flush=True)
'''
VARIANTS = {
    "plain OCR": PIPELINE,
    "Qt first": "import PySide6.QtWidgets\n" + PIPELINE,
    "OpenVINO before Qt": "import openvino\nimport PySide6.QtWidgets\n" + PIPELINE,
    "ok-script first": "import ok\n" + PIPELINE,
}

def run(label, args):
    log = tempfile.NamedTemporaryFile(delete=False, suffix=".log"); print(f"ORDER start {label}", flush=True)
    try:
        code = subprocess.run([sys.executable, *args], stdout=log, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, timeout=300).returncode
    except subprocess.TimeoutExpired:
        code = "timeout"
    log.close(); out = open(log.name, encoding="utf-8", errors="replace").read()
    runtime = [l for l in out.splitlines() if l.startswith("RUNTIME")]
    print(f"ORDER {label}: {'PASS' if code == 0 else f'FAIL {code}'}"
          + (" (MaxPool)" if "MaxPool" in out else "") + (f" {runtime[0]}" if runtime else ""), flush=True)

for label, source in VARIANTS.items():
    path = tempfile.NamedTemporaryFile(delete=False, suffix=".py", mode="w", encoding="utf-8")
    path.write(source.replace("result = ocr.ocr(frame)", SHOW_RUNTIME + "result = ocr.ocr(frame)")); path.close()
    run(label, [path.name])
run("TestCD", ["-u", "run_test.py", "tests/TestCD.py"])
