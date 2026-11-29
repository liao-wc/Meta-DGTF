# -*- coding: utf-8 -*-
"""Unified regression runner: quick (tests+resilience+MCP) / full (pytest+FastGate)."""
from __future__ import annotations
import argparse, json, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable

def run(name, args, timeout=900):
    t = time.time()
    p = subprocess.run([PY, *args], cwd=str(ROOT), capture_output=True,
                       text=True, encoding="utf-8", errors="replace",
                       timeout=timeout)
    tail = (p.stdout or "")[-1200:]
    return {"name": name, "ok": p.returncode == 0,
            "code": p.returncode, "seconds": round(time.time() - t, 1),
            "tail": tail}

def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--full", action="store_true")
    a = ap.parse_args()
    rows = []
    rows.append(run("pytest-mcp-autonomy", [
        "-m", "pytest",
        "dgtf_super_agent/tests/test_action_governor.py",
        "dgtf_super_agent/tests/test_hybrid_strategy.py",
        "dgtf_super_agent/tests/test_mcp_command.py",
        "dgtf_super_agent/tests/test_mcp_desktop.py",
        "dgtf_super_agent/tests/test_mcp_failure_semantics.py",
        "-q"], 300))
    rows.append(run("backend-resilience",
                    ["scripts/tests_backend_resilience.py"], 300))
    rows.append(run("mcp-acceptance-suite",
                    ["scripts/mcp_acceptance_suite.py"], 300))
    rows.append(run("storage-consistency",
                    ["scripts/storage_consistency_check.py"], 120))
    rows.append(run("health-patrol",
                    ["scripts/health_patrol.py", "3", "1"], 60))
    rows.append(run("doc-evidence",
                    ["scripts/doc_evidence_check.py"], 60))
    if a.full:
        rows.append(run("fast-gate", ["fast_gate.py"], 600))
        rows.append(run("pytest-all", ["-m", "pytest",
                                       "dgtf_super_agent/tests", "-q"], 900))
    out = {"schema": "meta_dgtf.regression.v1",
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "mode": "full" if a.full else "quick",
           "ok": all(r["ok"] for r in rows), "runs": rows}
    dst = ROOT / "docs" / "reports" / "regression_latest.json"
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({"ok": out["ok"], "mode": out["mode"],
                      "runs": [{k: r[k] for k in ("name", "ok", "seconds")}
                               for r in rows]}, ensure_ascii=False, indent=1))
    return 0 if out["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
