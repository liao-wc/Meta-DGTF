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
        if p.returncode != 0 and name in (
                "fast_gate", "file_integrity",
                "sync_numbers", "sync_snapshot"):
            # 编译/文件锁类瞬时失败重试一次
            time.sleep(1.5)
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
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument("--with-app", action="store_true")
    ap.add_argument("--tests", default="", help="逗号分隔的 unittest 模块")
    ap.add_argument("--parallel", action="store_true",
                    help="并行跑（更快，但可能触发 pycache/证据文件竞争）")
    args = ap.parse_args()
    tasks = []
    if args.tests:
        mods = [x.strip() for x in args.tests.split(",") if x.strip()]
        tasks.append(("unit", [sys.executable, "-m", "unittest"] + mods))
    else:
        tasks.append(("unit", [sys.executable, "-m", "unittest", "discover",
                               "-s", "dgtf_super_agent/tests",
                               "-t", "dgtf_super_agent"]))
    # 顺序：先编译/完整性/门禁，再 App 自测，最后同步数字。
    # App 自测会留下进程/文件锁；放在 fast_gate 前会触发 pycache WinError 5。
    tasks += [
        ("app_ops_coverage", [sys.executable, "scripts/app_ops_coverage.py"]),
        ("app_version", [sys.executable, "scripts/app_version_check.py"]),
        ("file_integrity", [sys.executable, "scripts/file_integrity_check.py"]),
        ("clean_pycache", [sys.executable, "-c",
                           "import shutil,pathlib;"
                           "[shutil.rmtree(p, ignore_errors=True) for p in "
                           "pathlib.Path('dgtf_super_agent/src').rglob('__pycache__')]"]),
        ("fast_gate", [sys.executable, "fast_gate.py"]),
    ]
    if args.with_app:
        tasks += [
            ("app_selftest", [sys.executable, "scripts/app_selftest_gate.py"]),
            ("sync_numbers", [sys.executable,
                              "scripts/sync_readme_numbers.py", "--write"]),
            ("sync_snapshot", [sys.executable,
                               "scripts/sync_snapshot_numbers.py"]),
        ]
    t0 = time.time()
    rows = []
    # 默认串行：unit/fast_gate/app_selftest 会编译同一批 .py 并写证据文件，
    # 并行会偶发 WinError 5 / file_integrity_fresh 假红。串行仍比 full
    # acceptance 快约 2–3 倍，优先保证门禁可信。
    if args.parallel:
        with ThreadPoolExecutor(max_workers=2) as ex:
            futs = {ex.submit(_run, n, c): n for n, c in tasks}
            for f in as_completed(futs):
                rows.append(f.result())
    else:
        for n, c in tasks:
            rows.append(_run(n, c))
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
