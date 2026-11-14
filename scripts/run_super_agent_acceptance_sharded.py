#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分片验收：把 14 套件拆成可续跑的批次，最后聚合为一次验收记录。

背景：并发会话会占用验收单飞锁，整跑常被打断。本脚本逐套件执行（每次只跑一个），
结果落盘到 runs/super_agent_acceptance_shards/<ts>/<suite>.json，可断点续跑；
全部完成后聚合为 docs/super_agent_acceptance_sharded_latest.json。

用法：
  python scripts/run_super_agent_acceptance_sharded.py                # 全部套件
  python scripts/run_super_agent_acceptance_sharded.py --only a,b,c  # 指定套件
  python scripts/run_super_agent_acceptance_sharded.py --resume runs/.../shards/x  # 续跑
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS))
import run_super_agent_acceptance as base  # noqa: E402
import _acceptance_gate as gate  # noqa: E402

OUT_DIR = ROOT / "docs"


def _suite_names():
    return [name for name, _cmd, _timeout in base.API_SUITES]


def _run_one(name, shard_dir, retries=3, retry_wait=10):
    out = shard_dir / (name + ".json")
    if out.is_file():
        try:
            d = json.loads(out.read_text(encoding="utf-8"))
            rows = d.get("suites") or []
            if rows and rows[0].get("name") == name:
                return json.loads(json.dumps({"suite": name, "ok": bool(rows[0].get("ok")),
                                             "skipped": "resume", "path": str(out)}))
        except Exception:
            pass
    for attempt in range(1, retries + 1):
        # App 重启窗口内先等健康，避免子脚本直接 ABORT（rc=2）。
        _gate_wait = time.time() + 180
        while time.time() < _gate_wait:
            try:
                if gate.health_once():
                    break
            except Exception:
                pass
            time.sleep(5)
        # 要求连续 30s 健康，避开 App 重启风暴中的“刚起来又重启”窗口。
        _stable_until = time.time() + 120
        _ok_since = None
        while time.time() < _stable_until:
            try:
                _h = gate.health_once()
            except Exception:
                _h = False
            if _h:
                if _ok_since is None:
                    _ok_since = time.time()
                elif time.time() - _ok_since >= 30:
                    break
            else:
                _ok_since = None
            time.sleep(3)
        p = subprocess.run([sys.executable, "-u", str(SCRIPTS / "run_super_agent_acceptance.py"),
                            "--only", name, "--out", str(out),
                            "--lock-wait", "20"],
                           cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=1200)
        tail = ((p.stdout or "") + (p.stderr or ""))[-800:]
        if p.returncode == 3:
            # 锁被占用：立即让位并记为 deferred，留给下次 --resume 续跑，
            # 不在此阻塞（并发环境下 300s 等待只会浪费时间）。
            return {"suite": name, "ok": False, "returncode": 3,
                    "deferred": True, "error": "acceptance_busy",
                    "attempts": attempt, "path": str(out)}
        ok = False
        try:
            d = json.loads(out.read_text(encoding="utf-8"))
            rows = d.get("suites") or []
            ok = bool(rows and rows[0].get("ok"))
        except Exception:
            pass
        # 非锁竞争失败（rc=1/2，常见于 App 重启窗口）：在重试配额内再试一次。
        if (not ok) and attempt < retries:
            time.sleep(retry_wait)
            continue
        return {"suite": name, "ok": ok, "returncode": p.returncode,
                "attempts": attempt, "path": str(out), "tail": tail}
    return {"suite": name, "ok": False, "returncode": 3,
            "attempts": retries, "error": "acceptance_busy", "path": str(out)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--resume", default="")
    ap.add_argument("--out", default=str(OUT_DIR / "super_agent_acceptance_sharded_latest.json"))
    ap.add_argument("--budget-min", type=float, default=15.0,
                    help="等待锁空闲并重试 deferred 套件的总预算（分钟）")
    args = ap.parse_args()
    names = _suite_names()
    if args.only.strip():
        wanted = [x.strip() for x in args.only.split(",") if x.strip()]
        names = [n for n in names if n in wanted]
    if args.resume.strip():
        shard_dir = Path(args.resume)
    else:
        shard_dir = ROOT / "runs" / "super_agent_acceptance_shards" / time.strftime("%Y%m%d_%H%M%S")
    shard_dir.mkdir(parents=True, exist_ok=True)
    rows_by = {}
    pending = list(names)
    deadline = time.time() + float(args.budget_min) * 60.0
    round_no = 0
    while pending and time.time() < deadline:
        round_no += 1
        for name in list(pending):
            row = _run_one(name, shard_dir)
            rows_by[name] = row
            print(("[PASS] " if row.get("ok") else "[FAIL] ") + name,
                  "rc=" + str(row.get("returncode")),
                  ("deferred" if row.get("deferred") else ""), flush=True)
            if not row.get("deferred"):
                pending.remove(name)
        if pending:
            time.sleep(30)
    rows = [rows_by.get(n, {"suite": n, "ok": False, "deferred": True,
                            "error": "not_run"}) for n in names]
    passed = sum(1 for r in rows if r.get("ok"))
    deferred = [r["suite"] for r in rows if r.get("deferred")]
    doc = {"ok": bool(rows) and passed == len(rows),
           "schema": "meta_dgtf.super_agent_acceptance_sharded.v1",
           "timestamp": time.time(), "shard_dir": str(shard_dir),
           "total": len(rows), "passed": passed,
           "deferred": deferred, "suites": rows}
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": doc["ok"], "passed": passed, "total": len(rows)},
                     ensure_ascii=False))
    print("report=" + str(out))
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
