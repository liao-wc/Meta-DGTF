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
    ("llm_key", "super_agent_llm_key_check.py", 120),
    ("runtime", "super_agent_runtime_check.py", 180),
    ("browser", "super_agent_browser_check.py", 180),
    ("local_run", "super_agent_local_run_check.py", 240),
    ("worktree", "super_agent_worktree_check.py", 300),
    ("v2", "super_agent_v2_check.py", 420),
    ("team", "super_agent_team_check.py", 600),
    ("source_webhook", "super_agent_source_check.py", 120),
    ("outbox_webhook", "super_agent_outbox_webhook_check.py", 180),
    ("github_outbound", "super_agent_github_outbound_check.py", 180),
    ("feishu_outbound", "super_agent_feishu_outbound_check.py", 180),
]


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
            _transient = any(x in (proc.stdout or "") + (proc.stderr or "")
                             for x in ("ConnectionResetError", "10054",
                                       "10061", "URLError",
                                       "远程主机强迫关闭", "积极拒绝"))
            if not ok and _transient:
                time.sleep(5)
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
            results.append({"name": name, "ok": bool(ok),
                            "returncode": proc.returncode,
                            "elapsed_s": round(time.time() - started, 1),
                            "retried": bool(_transient and not ok),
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
