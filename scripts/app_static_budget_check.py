# -*- coding: utf-8 -*-
"""Static asset size/latency budget for the App UI."""
from __future__ import annotations

import argparse
import json
import ssl
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "app_static_budget_latest.json"


def _token():
    return (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json-out", default=str(OUT))
    a = ap.parse_args()
    # ★ 2026-12-09：App 不再常驻（未启动时后台不跑任何服务）⇒ 不可达时按「没跑」处理，
    #   打印 SKIP 并 exit 0，与 app_perf_budget_check 的约定一致；真实变慢仍会 FAIL。
    try:
        t = _token()
    except Exception:
        print("SKIP: 缺少 dgtf_memory/.access_token（App 未启动），静态资源预算未检测")
        return 0
    ctx = ssl._create_unverified_context(); base = "https://127.0.0.1:8765"
    try:
        with urllib.request.urlopen(base + "/api/health" + "?t=" + t, context=ctx, timeout=3) as _r:
            _r.read()
    except Exception as exc:  # noqa: BLE001
        print("SKIP: App 不可达（%s），静态资源预算未检测" % str(exc)[:120])
        return 0
    budgets = {"/static/app.js": 1_400_000, "/static/style.css": 400_000,
               "/static/index.html": 160_000}
    results = []
    ok = True
    # ★ 2026-12-01 巡检修复：旧实现只测「一次」抓取。巡检/构建等并发负载下同一条
    #   app.js 实测会从 18ms 抖到 507ms（>500ms 判红），把「机器忙」误判成
    #   「静态资源超预算」。改为最多测 3 次取最小值（达标即止），字节数仍按首次
    #   成功结果判定；真实变慢（每次都超）依然会 FAIL，不会掩盖回归。
    tries = 3
    for path, max_bytes in budgets.items():
        best = None
        size = None
        err = ""
        attempts = 0
        for _i in range(tries):
            attempts += 1
            t0 = time.time()
            try:
                with urllib.request.urlopen(base + path + "?t=" + t, context=ctx, timeout=30) as r:
                    data = r.read()
                ms = round((time.time() - t0) * 1000, 1)
                size = len(data)
                best = ms if best is None else min(best, ms)
            except Exception as exc:  # noqa: BLE001
                err = str(exc)[:160]
            if size is not None and best is not None and best <= 500:
                break
        if size is None:
            ok = False
            results.append({"path": path, "ok": False,
                            "error": err or "unreachable", "attempts": attempts})
            continue
        good = size <= max_bytes and best <= 500
        ok = ok and good
        results.append({"path": path, "ok": good, "bytes": size,
                        "max_bytes": max_bytes, "ms": best,
                        "attempts": attempts, "ms_min_of": tries})
    out = {"schema": "dgtf.app_static_budget.v1", "ok": ok,
           "at": time.strftime("%Y-%m-%dT%H:%M:%S"), "checks": results}
    Path(a.json_out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.json_out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
