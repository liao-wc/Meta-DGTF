# -*- coding: utf-8 -*-
"""增量开发快速门禁：并行跑单测 + fast_gate + 覆盖/版本/完整性。

用法：
  python scripts/quick_round_gate.py            # 增量门禁（约 2-3 分钟）
  python scripts/quick_round_gate.py --with-app # 额外跑 App 自测（约 5 分钟）

完整 acceptance 只在里程碑跑，避免每个微改动都 10+ 分钟。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "quick_gate_latest.json"


def _run(name: str, cmd: list[str], timeout: int = 900) -> dict:
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
        out = ((p.stdout or "") + "\n" + (p.stderr or "")).strip()
        return {"name": name, "ok": p.returncode == 0,
                "rc": p.returncode, "sec": round(time.time() - t0, 1),
                "tail": out[-1200:]}
    except subprocess.TimeoutExpired:
        return {"name": name, "ok": False, "rc": -1,
                "sec": round(time.time() - t0, 1), "tail": "timeout"}
    except Exception as exc:  # noqa: BLE001
        return {"name": name, "ok": False, "rc": -1,
                "sec": round(time.time() - t0, 1), "tail": str(exc)[:500]}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-app", action="store_true")
    ap.add_argument("--tests", default="", help="逗号分隔的 unittest 模块")
    args = ap.parse_args()
    tasks = []
    if args.tests:
        mods = [x.strip() for x in args.tests.split(",") if x.strip()]
        tasks.append(("unit", [sys.executable, "-m", "unittest"] + mods))
    else:
        tasks.append(("unit", [sys.executable, "-m", "unittest", "discover",
                               "-s", "dgtf_super_agent/tests",
                               "-t", "dgtf_super_agent"]))
    tasks += [
        ("fast_gate", [sys.executable, "fast_gate.py"]),
        ("app_ops_coverage", [sys.executable, "scripts/app_ops_coverage.py"]),
        ("app_version", [sys.executable, "scripts/app_version_check.py"]),
        ("file_integrity", [sys.executable, "scripts/file_integrity_check.py"]),
    ]
    if args.with_app:
        tasks.append(("app_selftest", [sys.executable,
                                       "scripts/app_selftest_gate.py"]))
    t0 = time.time()
    rows = []
    with ThreadPoolExecutor(max_workers=2) as ex:
        futs = {ex.submit(_run, n, c): n for n, c in tasks}
        for f in as_completed(futs):
            rows.append(f.result())
    rows.sort(key=lambda x: x["name"])
    ok = all(r["ok"] for r in rows)
    out = {"schema": "dgtf.quick_gate.v1", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    for r in rows:
        print("%-18s %s  %6.1fs  rc=%s" % (
            r["name"], "PASS" if r["ok"] else "FAIL", r["sec"], r["rc"]))
        if not r["ok"]:
            print((r["tail"] or "")[-800:])
    print("QUICK GATE %s  %.1fs" % ("PASS" if ok else "FAIL", out["elapsed_s"]))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
