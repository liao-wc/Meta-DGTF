# -*- coding: utf-8 -*-
"""统一 Super Agent 实机验收套件：顺序运行关键端到端检查并汇总结果。"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "super_agent_acceptance_latest.json"

SUITES = [
    ("full_audit", ["scripts/app_full_check.py"], 240),
    ("local_sa_e2e", ["scripts/local_sa_e2e_check.py"], 180),
    ("unified_control", ["scripts/super_agent_unified_check.py"], 300),
    ("restart_recovery", ["scripts/super_agent_restart_recovery_check.py"], 180),
    ("goal_control_sync", ["scripts/dsh_goal_control_check.py"], 120),
    ("self_heal", ["scripts/super_agent_self_heal.py"], 120),
    ("perf_ux", ["scripts/app_performance_ux_check.py"], 180),
]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    started = time.time()
    rows = []
    for name, cmd, timeout in SUITES:
        t0 = time.time()
        row = {"name": name, "ok": False, "elapsed_s": 0,
               "returncode": None, "tail": ""}
        attempts = 0
        for _attempt in range(2):
            attempts += 1
            try:
                p = subprocess.run([sys.executable] + cmd, cwd=str(ROOT),
                                   capture_output=True, text=True,
                                   timeout=timeout)
                row["returncode"] = p.returncode
                row["elapsed_s"] = round(time.time() - t0, 1)
                text = (p.stdout or "") + (p.stderr or "")
                row["tail"] = text[-1600:]
                row["ok"] = (p.returncode == 0)
                if row["ok"]:
                    break
                time.sleep(2.0)
            except subprocess.TimeoutExpired as exc:
                row["elapsed_s"] = round(time.time() - t0, 1)
                row["tail"] = "TIMEOUT: " + str(exc)[:300]
                break
            except Exception as exc:  # noqa: BLE001
                row["elapsed_s"] = round(time.time() - t0, 1)
                row["tail"] = "ERROR: " + str(exc)[:300]
                break
        row["attempts"] = attempts
        rows.append(row)
        print("[" + ("PASS" if row["ok"] else "FAIL") + "] " + name
              + " · " + str(row["elapsed_s"]) + "s", flush=True)
        if not row["ok"] and row.get("tail"):
            print(row["tail"][-700:], flush=True)
    result = {
        "ok": all(x["ok"] for x in rows),
        "started": started,
        "elapsed_s": round(time.time() - started, 1),
        "suites": rows,
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({k: result[k] for k in ("ok", "elapsed_s")},
                     ensure_ascii=False))
    print("report=" + str(out))
    raise SystemExit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
