# -*- coding: utf-8 -*-
"""App 长跑稳定性/性能 soak 判据（零 LLM；App 未运行则 SKIP 不判红）。

目的：单次延迟门（app_perf_budget）只看「一次请求快不快」，看不出长时间轮询下的
内存/线程/延迟漂移。本脚本模拟面板真实轮询 60s，记录每接口 p50/p95/max、错误数，
以及 App 进程 RSS / 线程数变化，给出 PASS/FAIL。

用法：
    python -X utf8 scripts/app_soak_check.py --seconds 60
    python -X utf8 scripts/app_soak_check.py --seconds 60 --json-out docs/app_soak_latest.json
App 未运行 => 打印 SKIP、exit 0（没跑，不判红）。
"""
from __future__ import annotations

import argparse
import json
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
CTX = ssl._create_unverified_context()

# 模拟面板轮询的 12 个代表接口（含 5 个大响应，防「只测轻接口」）
ENDPOINTS = [
    "/api/health", "/api/status/sidebar", "/api/dashboard",
    "/api/schedule/pareto", "/api/consistency", "/api/outputs?limit=40",
    "/api/dsh/proposals", "/api/library/web", "/api/config",
    "/api/agent/v2main/health", "/api/agent/eml", "/api/chats",
]
P95_BUDGET_MS = 400.0     # 全局 p95 上限（预算门单接口 60-200ms 的宽松版）
MAX_ERRORS = 0
MAX_RSS_GROWTH_MB = 80.0
MAX_THREAD_GROWTH = 30


def _token() -> str:
    try:
        return (ROOT / "dgtf_memory" / ".access_token").read_text(
            encoding="utf-8").strip()
    except Exception:  # noqa: BLE001
        return ""


def _get(path: str, token: str, timeout: float = 30.0):
    url = (BASE + path + ("&" if "?" in path else "?")
           + "t=" + urllib.parse.quote(token))
    req = urllib.request.Request(url, headers={"X-DGTF-Token": token})
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
        r.read()
    return (time.perf_counter() - t0) * 1000.0


def _app_pid() -> int:
    try:
        out = subprocess.run(["netstat", "-ano"], capture_output=True, text=True,
                             encoding="utf-8", errors="replace", timeout=20).stdout
        for line in out.splitlines():
            if "127.0.0.1:8765" in line and "LISTENING" in line.upper():
                return int(line.split()[-1])
    except Exception:  # noqa: BLE001
        pass
    return 0


def _proc_metrics(pid: int) -> dict:
    try:
        out = subprocess.run(
            ["powershell", "-NoProfile", "-Command",
             "Get-Process -Id %d | Select-Object WorkingSet64,"
             "@{n='Threads';e={$_.Threads.Count}} | ConvertTo-Json" % pid],
            capture_output=True, text=True, encoding="utf-8",
            errors="replace", timeout=20).stdout
        d = json.loads(out)
        return {"rss_mb": d.get("WorkingSet64", 0) / 1048576.0,
                "threads": int(d.get("Threads") or 0)}
    except Exception:  # noqa: BLE001
        return {}


def _pct(vals, q):
    if not vals:
        return None
    s = sorted(vals)
    i = min(len(s) - 1, max(0, int(round((len(s) - 1) * q))))
    return s[i]


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seconds", type=float, default=60.0)
    ap.add_argument("--json-out", default="")
    args = ap.parse_args()

    token = _token()
    if not token:
        print("SKIP: 缺少 dgtf_memory/.access_token（App 未启动），soak 未检测")
        return 0
    try:
        _get("/api/health", token, timeout=8)
    except Exception as exc:  # noqa: BLE001
        print("SKIP: App 不可达（%s），soak 未检测" % str(exc)[:120])
        return 0

    pid = _app_pid()
    m0 = _proc_metrics(pid) if pid else {}
    stats = {p: {"ms": [], "err": 0} for p in ENDPOINTS}
    samples = []
    t_end = time.time() + max(5.0, args.seconds)
    n = 0
    while time.time() < t_end:
        p = ENDPOINTS[n % len(ENDPOINTS)]
        n += 1
        try:
            ms = _get(p, token)
            stats[p]["ms"].append(ms)
        except Exception:  # noqa: BLE001
            stats[p]["err"] += 1
        if n % 60 == 0:
            mm = _proc_metrics(pid) if pid else {}
            if mm:
                samples.append({"t": round(time.time(), 1), **mm})
        time.sleep(0.05)

    all_ms = [x for p in ENDPOINTS for x in stats[p]["ms"]]
    errors = sum(stats[p]["err"] for p in ENDPOINTS)
    m1 = _proc_metrics(pid) if pid else {}
    rss_delta = ((m1.get("rss_mb", 0) - m0.get("rss_mb", 0))
                 if m0 and m1 else None)
    th_delta = ((m1.get("threads", 0) - m0.get("threads", 0))
                if m0 and m1 else None)
    p95 = _pct(all_ms, 0.95)
    fails = []
    if errors > MAX_ERRORS:
        fails.append("错误数 %d > %d" % (errors, MAX_ERRORS))
    if p95 is not None and p95 > P95_BUDGET_MS:
        fails.append("全局 p95 %.1fms > %.0fms" % (p95, P95_BUDGET_MS))
    if rss_delta is not None and rss_delta > MAX_RSS_GROWTH_MB:
        fails.append("RSS 增长 %.1fMB > %.0fMB" % (rss_delta, MAX_RSS_GROWTH_MB))
    if th_delta is not None and th_delta > MAX_THREAD_GROWTH:
        fails.append("线程增长 %d > %d" % (th_delta, MAX_THREAD_GROWTH))

    rows = []
    for p in ENDPOINTS:
        v = stats[p]["ms"]
        rows.append({"path": p, "n": len(v),
                     "mean": round(sum(v) / len(v), 1) if v else None,
                     "p95": round(_pct(v, 0.95), 1) if v else None,
                     "max": round(max(v), 1) if v else None,
                     "errors": stats[p]["err"]})
    out = {"schema": "dgtf.app_soak.v1", "ts": time.time(),
           "seconds": args.seconds, "requests": n, "pid": pid,
           "rss_mb": {"start": round(m0.get("rss_mb", 0), 1),
                      "end": round(m1.get("rss_mb", 0), 1),
                      "delta": round(rss_delta, 1) if rss_delta is not None else None},
           "threads": {"start": m0.get("threads"), "end": m1.get("threads"),
                       "delta": th_delta},
           "p95_ms": round(p95, 1) if p95 is not None else None,
           "errors": errors, "rows": rows, "rss_samples": samples,
           "ok": not fails, "fails": fails}
    print("%-30s %5s %7s %7s %7s %5s" % ("接口", "n", "mean", "p95", "max", "err"))
    for r in rows:
        print("%-30s %5d %7s %7s %7s %5d"
              % (r["path"], r["n"], r["mean"], r["p95"], r["max"], r["errors"]))
    print("\n请求 %d 次，错误 %d；全局 p95 %.1fms；RSS %.1f→%.1fMB（%s），线程 %s→%s（%s）"
          % (n, errors, p95 or 0, out["rss_mb"]["start"], out["rss_mb"]["end"],
             ("%+.1fMB" % rss_delta) if rss_delta is not None else "?",
             m0.get("threads"), m1.get("threads"),
             ("%+d" % th_delta) if th_delta is not None else "?"))
    if args.json_out:
        p = Path(args.json_out)
        if not p.is_absolute():
            p = ROOT / p
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("APP SOAK: %s%s" % ("PASS" if not fails else "FAIL",
                              "" if not fails else " -> " + "; ".join(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
