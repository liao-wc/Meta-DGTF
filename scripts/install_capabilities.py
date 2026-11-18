# -*- coding: utf-8 -*-
"""Install Super Agent optional capabilities into the authorized local D drive."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TARGET = Path(r"D:\DGTF_runtime_deps")
PACKAGES = ["beautifulsoup4", "lxml", "pypdf", "openpyxl",
            "python-docx", "python-pptx", "pillow", "httpx"]
IMPORTS = ["bs4", "lxml", "pypdf", "openpyxl", "docx", "pptx", "PIL", "httpx"]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--target", default=str(TARGET))
    ap.add_argument("--no-install", action="store_true")
    a = ap.parse_args()
    target = Path(a.target)
    target.mkdir(parents=True, exist_ok=True)
    if not a.no_install:
        cmd = [sys.executable, "-m", "pip", "install",
               "--disable-pip-version-check", "--no-input",
               "--target", str(target)] + PACKAGES
        print("RUN", " ".join(cmd), flush=True)
        rc = subprocess.call(cmd)
        print("pip_rc", rc, flush=True)
    sys.path.insert(0, str(target))
    checks = {}
    for m in IMPORTS:
        try:
            __import__(m)
            checks[m] = True
        except Exception:
            checks[m] = False
    out = {"schema": "meta_dgtf.super_agent.capabilities.v1",
           "target": str(target), "packages": PACKAGES,
           "imports": checks, "all_ok": all(checks.values()),
           "created": time.strftime("%Y-%m-%dT%H:%M:%S")}
    manifest = ROOT / "capabilities" / "manifest.json"
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                        encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if out["all_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
