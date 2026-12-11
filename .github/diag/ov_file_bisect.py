"""Find which file removed by openvino-minimal TestCD needs: add them back group by group."""
import glob, os, shutil, subprocess, sys, tempfile, zipfile
import openvino

libs = os.path.join(os.path.dirname(openvino.__file__), "libs")
pkg = os.path.dirname(openvino.__file__)

def run(label, *cmd):
    # Output goes to a file: a child process left behind by run_test.py would keep a pipe open forever.
    log = tempfile.NamedTemporaryFile(delete=False, suffix=".log")
    print(f"BISECT start {label}", flush=True)
    try:
        code = subprocess.run([sys.executable, *cmd], stdout=log, stderr=subprocess.STDOUT,
                              stdin=subprocess.DEVNULL, timeout=300).returncode
    except subprocess.TimeoutExpired:
        code = "timeout"
    log.close()
    out = open(log.name, encoding="utf-8", errors="replace").read()
    status = "PASS" if code == 0 else f"FAIL {code}"
    print(f"BISECT {label}: {status}" + (" (MaxPool)" if "MaxPool" in out else ""), flush=True)
    return code == 0

run("standalone model test", ".github/diag/ocr_model_test.py")
run("standalone pipeline test", ".github/diag/ocr_pipeline_test.py")
run("TestCD baseline", "-u", "run_test.py", "tests/TestCD.py")

tmp = tempfile.mkdtemp()
subprocess.run([sys.executable, "-m", "pip", "download", "openvino==2026.5.1", "--no-deps", "-d", tmp, "-q"], check=True)
wheel = zipfile.ZipFile(glob.glob(os.path.join(tmp, "*.whl"))[0])
missing = [n for n in wheel.namelist() if n.startswith("openvino/") and not n.endswith("/")
           and not os.path.exists(os.path.join(os.path.dirname(pkg), n))]
print("BISECT missing files:", len(missing))
groups = [
    ("AUTO/HETERO/BATCH plugins", lambda n: any(k in n for k in ("auto_plugin", "auto_batch", "hetero"))),
    ("GPU plugin + cache.json", lambda n: "gpu_plugin" in n or n.endswith("cache.json")),
    ("frontends", lambda n: "frontend" in n and n.endswith(".dll")),
    ("plugins.xml / other libs", lambda n: n.startswith("openvino/libs/")),
    ("everything else", lambda n: True),
]
done = set()
for label, pick in groups:
    batch = [n for n in missing if n not in done and pick(n)]
    for n in batch:
        target = os.path.join(os.path.dirname(pkg), n)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with wheel.open(n) as src, open(target, "wb") as dst:
            shutil.copyfileobj(src, dst)
    done.update(batch)
    print(f"BISECT added {label}: {[os.path.basename(n) for n in batch][:12]}{'...' if len(batch) > 12 else ''}")
    if batch and run(f"TestCD after adding {label}", "-u", "run_test.py", "tests/TestCD.py"):
        break
