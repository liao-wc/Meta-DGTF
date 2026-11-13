# -*- coding: utf-8 -*-
"""门禁用真实 Edge E2E：App 不可达时 SKIP（不阻塞离线门禁）。"""
from __future__ import annotations
import json, ssl, subprocess, sys, urllib.request
from pathlib import Path

# Windows 控制台默认 GBK：转发子进程 UTF-8 输出时必须先切 UTF-8，否则 print 崩。
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:  # noqa: BLE001
        pass
ROOT = Path(".").resolve()
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()


def health() -> bool:
    try:
        ctx = ssl._create_unverified_context()
        with urllib.request.urlopen("https://127.0.0.1:8765/api/health?t=" + TOKEN,
                                    timeout=3, context=ctx) as r:
            return json.loads(r.read().decode("utf-8")).get("ok") is True
    except Exception:
        return False


def main() -> int:
    if not health():
        print("SKIP browser_e2e: App not running")
        return 0
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "browser_e2e_check.py"),
                        "--headless"], cwd=str(ROOT), timeout=240,
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", stdin=subprocess.DEVNULL)
    print((p.stdout or "")[-2000:])
    if p.returncode != 0:
        print((p.stderr or "")[-2000:])
        return p.returncode
    try:
        d = json.loads((ROOT / "docs" / "browser_e2e_latest.json").read_text(encoding="utf-8-sig"))
        return 0 if d.get("ok") else 1
    except Exception as e:  # noqa: BLE001
        print("browser evidence read failed:", e)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
