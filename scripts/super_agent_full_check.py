#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Run the complete Super Agent acceptance suite and summarize results."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = [
    ("ui_contract", "super_agent_ui_contract_check.py", 120),
    ("router", "super_agent_router_check.py", 120),
    ("coordinator", "super_agent_coordinator_check.py", 120),
    ("session_permissions", "super_agent_session_permissions_check.py", 120),
    ("llm_key", "super_agent_llm_key_check.py", 120),
    ("runtime", "super_agent_runtime_check.py", 180),
    ("browser", "super_agent_browser_check.py", 180),
    ("gui_auth", "super_agent_gui_auth_check.py", 120),
    ("dsh_recovery", "super_agent_dsh_recovery_check.py", 120),
    ("local_run", "super_agent_local_run_check.py", 700),
    ("no_queue", "super_agent_no_queue_check.py", 240),
    ("main_no_queue", "super_agent_main_no_queue_check.py", 120),
    ("goal_scope", "super_agent_goal_scope_check.py", 120),
    ("worktree", "super_agent_worktree_check.py", 700),
    ("v2", "super_agent_v2_check.py", 420),
    ("team", "super_agent_team_check.py", 600),
    ("team_unify", "super_agent_team_unify_check.py", 120),
    ("team_aggregation", "super_agent_team_aggregation_check.py", 900),
    ("source_webhook", "super_agent_source_check.py", 120),
    ("outbox_webhook", "super_agent_outbox_webhook_check.py", 180),
    ("outbox_preflight", "super_agent_outbox_preflight_check.py", 120),
    ("github_outbound", "super_agent_github_outbound_check.py", 180),
    ("feishu_outbound", "super_agent_feishu_outbound_check.py", 180),
]


def _app_ready(timeout=120):
    import ssl
    import urllib.request
    token = ""
    try:
        token = (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:
        return False
    ctx = ssl._create_unverified_context()
    end = time.time() + max(1, timeout)
    while time.time() < end:
        try:
            with urllib.request.urlopen(
                    "https://127.0.0.1:8765/api/health?t=" + token,
                    context=ctx, timeout=5) as resp:
                data = json.loads(resp.read().decode("utf-8", "replace"))
            if data.get("ok"):
                return True
        except Exception:
            pass
        time.sleep(2)
    return False


def _run_script(path, timeout):
    proc = subprocess.run(
        [sys.executable, str(path)],
        cwd=str(ROOT), capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout)
    tail = (proc.stdout or "")[-1200:]
    try:
        parsed = json.loads(proc.stdout or "{}")
        ok = bool(parsed.get("ok"))
    except Exception:
        ok = proc.returncode == 0
    return proc, tail, ok


def main():
    results = []
    for name, script, timeout in SCRIPTS:
        path = ROOT / "scripts" / script
        started = time.time()
        if not path.is_file():
            results.append({"name": name, "ok": False,
                            "error": "missing_script", "elapsed_s": 0})
            continue
        try:
            _app_ready(120)
            proc, tail, ok = _run_script(path, timeout)
            _transient = any(x in (proc.stdout or "") + (proc.stderr or "")
                             for x in ("ConnectionResetError", "10054",
                                       "10061", "URLError",
                                       "远程主机强迫关闭", "积极拒绝"))
            _attempt = 0
            while (not ok and (_transient or not (proc.stdout or "").strip())
                   and _attempt < 2):
                _attempt += 1
                _app_ready(180)
                proc, tail, ok = _run_script(path, timeout)
                _transient = any(x in (proc.stdout or "") + (proc.stderr or "")
                                 for x in ("ConnectionResetError", "10054",
                                           "10061", "URLError",
                                           "远程主机强迫关闭", "积极拒绝"))
            results.append({"name": name, "ok": bool(ok),
                            "returncode": proc.returncode,
                            "elapsed_s": round(time.time() - started, 1),
                            "retried": _attempt > 0,
                            "tail": tail})
        except subprocess.TimeoutExpired:
            results.append({"name": name, "ok": False,
                            "error": "timeout", "timeout_s": timeout,
                            "elapsed_s": round(time.time() - started, 1)})
        except Exception as exc:  # noqa: BLE001
            results.append({"name": name, "ok": False,
                            "error": str(exc)[:200],
                            "elapsed_s": round(time.time() - started, 1)})
    out = {"ok": all(r.get("ok") for r in results),
           "passed": sum(1 for r in results if r.get("ok")),
           "total": len(results), "results": results}
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
