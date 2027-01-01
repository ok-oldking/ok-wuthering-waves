"""Package ok-ww for Apple Silicon as DMG, update ZIP and update index.

Run on an arm64 Mac with Node 20+, Python 3.11+ and PyYAML and, unless
--launcher is a compiled pyappify-macos, Rust stable on PATH:

    python3 build_macos.py v1.2.0 --pyappify ../pyappify

The checkout is not changed. The current commit is packaged, without local
edits, and only the files listed in deploy.txt, as in the Windows releases.
"""
import argparse
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parent


def stage(target, version):
    subprocess.run(["git", "clone", "-q", "--shared", ROOT, target], check=True)
    subprocess.run(["git", "-C", target, "tag", "-f", "--no-sign", version], check=True, stdout=subprocess.DEVNULL)
    config = target / "config.py"
    text, count = re.subn(r'^version = ".+"', f'version = "{version}"', config.read_text(encoding="utf-8"),
                          flags=re.MULTILINE)
    if count != 1:
        raise SystemExit(f"Expected one version in {config.name}, found {count}")
    config.write_text(text, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("version", help="application version, such as v1.2.0")
    parser.add_argument("--pyappify", type=Path, required=True, help="pyappify checkout with tools/pack.py")
    parser.add_argument("--action", type=Path, help="pyappify-action checkout (default: next to pyappify)")
    parser.add_argument("--client", type=Path, help="pyappify-python checkout (default: next to pyappify)")
    parser.add_argument("--launcher", type=Path, help="compiled pyappify-macos (default: build it from pyappify)")
    parser.add_argument("--python-archive", type=Path, help="local copy of the pinned CPython archive")
    parser.add_argument("--output", type=Path, help="new folder (default: pyappify_dist/mac-arm64/VERSION)")
    args = parser.parse_args()
    output = args.output or ROOT / "pyappify_dist/mac-arm64" / args.version
    with tempfile.TemporaryDirectory(prefix="ok-ww-") as temp:
        source = Path(temp).resolve() / "source"
        stage(source, args.version)
        command = [sys.executable, args.pyappify.resolve(strict=True) / "tools/pack.py", "--target", "mac-arm64",
                   "--app", source, "--config", source / "pyappify-macos.yml", "--deploy", source / "deploy.txt",
                   "--tag", args.version, "--output", output.resolve()]
        for name in ("action", "client", "launcher", "python_archive"):
            if value := getattr(args, name):
                command += ["--" + name.replace("_", "-"), value.resolve(strict=True)]
        # pack.py copies the files without .git. The history gives the release notes.
        subprocess.run(command, check=True, env={**os.environ, "GIT_DIR": str(source / ".git")})


if __name__ == "__main__":
    main()
