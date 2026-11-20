# -*- coding: utf-8 -*-
"""App 关键接口性能预算门（零 LLM；App 未运行则 SKIP 不判红）。

背景：2026-11-20 的 26 轮优化把面板接口从 0.1-0.8s 降到毫秒级，但此前没有
「预算门」——以后任何一次改动只要把某接口拖回百毫秒级，没有任何门会红。
本脚本用固定预算检查真实 HTTP 延迟（每个接口取 2 次中较小值），逐项列出。

用法：
    python scripts/app_perf_budget_check.py                 # 人读 + 判红/绿
    python scripts/app_perf_budget_check.py --json-out docs/app_perf_budget_latest.json
App 未运行（/api/health 不可达）=> 打印 SKIP、exit 0（没跑，不判红）。
"""
from __future__ import annotations

import json
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://127.0.0.1:8765"
CTX = ssl._create_unverified_context()

# (path, budget_ms) —— 预算取当前实测的 3-10 倍，只拦「数量级回归」。
BUDGETS = [
    ("/api/health", 150),
    ("/api/status/sidebar", 200),
    ("/api/schedule/pareto", 200),
    ("/api/consistency", 250),
    ("/api/schedule/v2", 200),
    ("/api/outputs?limit=40", 250),
    ("/api/dashboard", 300),
    ("/api/dsh/proposals", 350),
    ("/api/library/web", 400),
    ("/api/library/local", 200),
    ("/api/git/status", 200),
    ("/api/config", 200),
]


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
        body = r.read()
        return r.status, (time.perf_counter() - t0) * 1000.0, len(body)


def main() -> int:
    token = _token()
    if not token:
        print("SKIP: 缺少 dgtf_memory/.access_token（App 未启动），性能预算未检测")
        return 0
    try:
        _get("/api/health", token, timeout=8)
    except Exception as exc:  # noqa: BLE001
        print("SKIP: App 不可达（%s），性能预算未检测" % str(exc)[:120])
        return 0

    rows = []
    fails = []
    for path, budget in BUDGETS:
        best = None
        size = 0
        err = ""
        for _ in range(2):
            try:
                st, ms, n = _get(path, token)
                if st != 200:
                    err = "HTTP %s" % st
                    continue
                size = n
                best = ms if best is None else min(best, ms)
            except Exception as exc:  # noqa: BLE001
                err = "%s: %s" % (type(exc).__name__, str(exc)[:100])
        ok = (best is not None) and (best <= float(budget))
        row = {"path": path, "budget_ms": budget,
               "ms": (round(best, 1) if best is not None else None),
               "size_kb": round(size / 1024.0, 1),
               "ok": bool(ok), "error": err}
        rows.append(row)
        if not ok:
            fails.append(row)
        print(("%-4s %-32s %8s ms / budget %5s ms  %8.1fKB  %s")
              % ("PASS" if ok else "FAIL", path,
                 ("%.1f" % best) if best is not None else "-",
                 budget, size / 1024.0, err))
    out = {"schema": "dgtf.app_perf_budget.v1", "ts": time.time(),
           "base": BASE, "ok": not fails, "rows": rows,
           "fails": [r["path"] for r in fails]}
    try:
        for a, i in ((sys.argv, 1),):
            pass
        if "--json-out" in sys.argv:
            p = Path(sys.argv[sys.argv.index("--json-out") + 1])
            if not p.is_absolute():
                p = ROOT / p
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                         encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    print("APP PERF BUDGET: %s（%d 项，失败 %d）"
          % ("PASS" if not fails else "FAIL", len(rows), len(fails)))
    return 0 if not fails else 1


if __name__ == "__main__":
    raise SystemExit(main())
