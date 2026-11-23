# -*- coding: utf-8 -*-
"""App cold-start budget check (does not touch the user's 8765 instance)."""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "app_startup_latest.json"


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=10.0)
    ap.add_argument("--json-out", default=str(OUT))
    a = ap.parse_args()
    port = _free_port(); token = "startup_%d" % os.getpid()
    cmd = [sys.executable, "-u", str(ROOT / "dgtf_app" / "server.py"),
           "--port", str(port), "--http", "--no-agent-daemon",
           "--local-chain-watchdog", "off", "--token", token]
    env = dict(os.environ); env.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
    _tok_path = ROOT / "dgtf_memory" / ".access_token"
    _saved_tok = None
    try:
        _saved_tok = _tok_path.read_bytes()
    except Exception:
        _saved_tok = None
    t0 = time.time(); p = subprocess.Popen(cmd, cwd=str(ROOT), env=env,
                                           stdout=subprocess.DEVNULL,
                                           stderr=subprocess.DEVNULL)
    ready = None
    try:
        for _ in range(int(a.budget * 10) + 20):
            time.sleep(0.2)
            try:
                with urllib.request.urlopen(
                        "http://127.0.0.1:%d/api/health?t=%s" % (port, token),
                        timeout=2) as r:
                    if r.status == 200:
                        ready = time.time() - t0; break
            except Exception:
                pass
    finally:
        try:
            p.terminate(); p.wait(timeout=10)
        except Exception:
            try: p.kill()
            except Exception: pass
        # 临时 server 会写 .access_token；必须恢复主 App 的 token，避免 401。
        try:
            if _saved_tok is not None:
                _tok_path.write_bytes(_saved_tok)
            else:
                _tok_path.unlink(missing_ok=True)
        except Exception:
            pass
    ok = ready is not None and ready <= a.budget
    out = {"schema": "dgtf.app_startup_budget.v1", "ok": ok,
           "startup_s": round(ready, 2) if ready else None,
           "budget_s": a.budget, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    Path(a.json_out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
