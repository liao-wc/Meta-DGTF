# -*- coding: utf-8 -*-
"""App cold-start budget check (does not touch the user's 8765 instance).

Retries once so a transient full-system load spike does not produce a false red.

★ 2026-11-24 修复「环境不感知」三重缺陷（曾导致 fast_gate 挂 18 分钟并产出 6 个假红）：
  1) 解释器不再盲用 sys.executable。server.py 依赖 yaml 等第三方包，而门禁可能被
     PATH 上的精简解释器（如 managed python）拉起 —— 那种环境下 server 秒崩，门禁
     却毫无察觉。现在先选一个**真能 import yaml** 的解释器来跑 server，并把选中的
     路径写进证据（interpreter 字段，可审计）。
  2) 子进程 stderr 不再丢进 DEVNULL。崩溃原因写进 attempt_detail，看得见死因。
  3) 轮询不再死等满 120 次。每轮检查 p.poll()，进程已退出 ⇒ 立即收敛并上报。

三态：ok=true（达标）/ ok=false（真超预算）/ skipped=true（本机找不到带依赖的解释器
—— 显式跳过，不算失败；但证据里 skipped 必须可见，不冒充通过）。
"""
from __future__ import annotations

import argparse
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _child_python import pick_python  # noqa: E402 —— 解释器解析唯一真相源

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "app_startup_latest.json"

# server.py 顶层必须 import 的第三方包；缺一个就起不来。
_REQUIRED_IMPORTS = "import yaml"


def _free_port():
    s = socket.socket(); s.bind(("127.0.0.1", 0)); p = s.getsockname()[1]; s.close(); return p


def _tail(path: str, n: int = 12) -> str:
    try:
        lines = Path(path).read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-n:])[:1500]
    except Exception:  # noqa: BLE001
        return ""


def _write(a, out):
    Path(a.json_out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=10.0)
    ap.add_argument("--attempts", type=int, default=2)
    ap.add_argument("--json-out", default=str(OUT))
    a = ap.parse_args()
    env = dict(os.environ); env.update({"PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"})
    tok_path = ROOT / "dgtf_memory" / ".access_token"
    try:
        saved_tok = tok_path.read_bytes()
    except Exception:
        saved_tok = None

    server_py, probes = pick_python()
    if server_py is None:
        # 环境缺依赖：显式跳过，不判红，也不冒充通过。
        _write(a, {"schema": "dgtf.app_startup_budget.v1", "ok": False,
                   "skipped": True,
                   "skip_reason": "no interpreter with required deps (%s)" % _REQUIRED_IMPORTS,
                   "startup_s": None, "attempts": [], "attempt_detail": [],
                   "interpreter": None, "interpreter_probes": probes[-6:],
                   "budget_s": a.budget, "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
        return 0

    attempts = []
    detail = []
    try:
        for _try in range(max(1, int(a.attempts))):
            port = _free_port(); token = "startup_%d_%d" % (os.getpid(), _try)
            cmd = [server_py, "-u", str(ROOT / "dgtf_app" / "server.py"),
                   "--port", str(port), "--http", "--no-agent-daemon",
                   "--local-chain-watchdog", "off", "--token", token]
            errfile = tempfile.NamedTemporaryFile(
                prefix="dgtf_startup_err_", suffix=".log", delete=False, mode="wb")
            t0 = time.time()
            p = subprocess.Popen(cmd, cwd=str(ROOT), env=env,
                                 stdout=subprocess.DEVNULL, stderr=errfile)
            ready = None; died = False
            try:
                for _ in range(int(a.budget * 10) + 20):
                    time.sleep(0.2)
                    if p.poll() is not None:  # ★ 早退：进程已退出，不必等满预算窗
                        died = True
                        break
                    try:
                        with urllib.request.urlopen(
                                "http://127.0.0.1:%d/api/health?t=%s"
                                % (port, token), timeout=2) as r:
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
                errfile.close()
            tail = _tail(errfile.name)
            try:
                os.unlink(errfile.name)
            except Exception:  # noqa: BLE001
                pass
            attempts.append(round(ready, 2) if ready else None)
            entry = {"attempt": _try, "startup_s": round(ready, 2) if ready else None}
            if died:
                entry["error"] = "server exited before ready (rc=%s)" % p.returncode
                entry["stderr_tail"] = tail
            elif ready is None:
                entry["error"] = "timeout waiting /api/health"
                if tail:
                    entry["stderr_tail"] = tail
            detail.append(entry)
            if ready is not None and ready <= a.budget:
                break
            if died:
                break  # 崩溃不是抖动，重试无意义
    finally:
        # 临时 server 会写 .access_token；必须恢复主 App 的 token，避免 401。
        try:
            if saved_tok is not None:
                tok_path.write_bytes(saved_tok)
            else:
                tok_path.unlink(missing_ok=True)
        except Exception:
            pass

    good = [x for x in attempts if x is not None]
    best = min(good) if good else None
    ok = best is not None and best <= a.budget
    _write(a, {"schema": "dgtf.app_startup_budget.v1", "ok": ok, "skipped": False,
               "startup_s": best, "attempts": attempts, "attempt_detail": detail,
               "interpreter": server_py, "budget_s": a.budget,
               "at": time.strftime("%Y-%m-%dT%H:%M:%S")})
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
