# -*- coding: utf-8 -*-
"""M0/M4 performance harness for Super Agent 11-layer pipeline.

Measures (no paid API by default):
1. in-process pure-chat pipeline latency (fake backend)
2. plan()-only latency (fleet availability + ordering)
3. publication/run artifact size
4. cold import time of dgtf_arch / backend_impls
5. optional App dry-run latency (if App service is online)

Usage:
    python scripts/perf_sa_bench.py
    python scripts/perf_sa_bench.py --json-out docs/reports/sa_baseline_perf.json
"""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_super_agent.src import backend_dispatch as bd  # noqa: E402
from dgtf_super_agent.tests import chat_golden_support as golden  # noqa: E402


def _pct(values, p):
    if not values:
        return 0.0
    vals = sorted(values)
    idx = min(len(vals) - 1, max(0, int(round((p / 100.0) * (len(vals) - 1)))))
    return float(vals[idx])


def _summ(values, digits=2):
    return {"n": len(values),
            "p50": round(statistics.median(values), digits) if values else 0.0,
            "p95": round(_pct(values, 95), digits),
            "min": round(min(values), digits) if values else 0.0,
            "max": round(max(values), digits) if values else 0.0,
            "mean": round(statistics.fmean(values), digits) if values else 0.0}


def _cold_import_ms(module: str) -> float:
    code = ("import sys,time;sys.path.insert(0,%r);t=time.perf_counter();"
            "import %s;print((time.perf_counter()-t)*1000)"
            % (str(ROOT), module))
    try:
        p = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT),
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=60)
        return round(float((p.stdout or "0").strip() or 0), 2) if p.returncode == 0 else -1.0
    except Exception:
        return -1.0


def _app_dry_ms(n: int = 5) -> dict:
    import ssl
    import urllib.request
    try:
        tok = (ROOT / "dgtf_memory" / ".access_token").read_text().strip()
    except Exception:
        return {"ok": False, "reason": "no_token"}
    if not tok:
        return {"ok": False, "reason": "no_token"}
    ctx = ssl._create_unverified_context()
    base = "https://127.0.0.1:8765"
    out = []

    def req(path, data=None, timeout=60):
        sep = "&" if "?" in path else "?"
        url = base + path + sep + "t=" + tok
        if data is None:
            r = urllib.request.Request(url)
        else:
            r = urllib.request.Request(
                url, data=json.dumps(data).encode(),
                headers={"Content-Type": "application/json"}, method="POST")
        with urllib.request.urlopen(r, context=ctx, timeout=timeout) as resp:
            return json.loads(resp.read().decode())

    try:
        # Warm the App route before timing (cold start/self-check is not the
        # steady-state latency this gate measures).
        try:
            req("/api/super_agent/unified/run", {
                "task": "性能基线 warmup", "dry_run": True, "async": True,
                "local_session_id": "perf-warmup"})
        except Exception:
            pass
        for i in range(n):
            t0 = time.perf_counter()
            start = req("/api/super_agent/unified/run", {
                "task": "性能基线 dry_run", "dry_run": True, "async": True,
                "perf_probe": True,
                "local_session_id": "perf-%d-%d" % (int(time.time()), i)})
            run = (start or {}).get("run") or {}
            rid = str(run.get("id") or "")
            latest = run
            deadline = time.time() + 60
            while time.time() < deadline:
                if str(latest.get("status") or "") in ("done", "error"):
                    break
                time.sleep(0.02)
                st = req("/api/super_agent/unified/status?run_id=" + rid)
                cur = (st or {}).get("latest") or {}
                if str(cur.get("id") or "") == rid:
                    latest = cur
            out.append((time.perf_counter() - t0) * 1000.0)
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "reason": "%s: %s" % (type(exc).__name__, str(exc)[:160]),
                "samples_ms": [round(x, 2) for x in out]}
    return {"ok": True, **_summ(out)}


def bench(n_chat: int = 30, n_plan: int = 200, app_n: int = 5) -> dict:
    root = Path(tempfile.mkdtemp(prefix="sa_perf_"))
    chat_ms = []
    plan_ms = []
    run_json_bytes = []
    artifact_bytes = []
    files_n = []
    try:
        reg = bd.BackendRegistry()
        reg.register(golden.GoldenBackend("固定答案"))
        for _ in range(20):
            bd.plan("你好", {}, reg)
        for _ in range(n_plan):
            _t = time.perf_counter()
            bd.plan("你好", {}, reg)
            plan_ms.append((time.perf_counter() - _t) * 1000.0)
        plan_only = statistics.median(plan_ms) if plan_ms else 0.0

        for i in range(n_chat):
            case = {"id": "p%03d" % i, "task": "你好", "answer": "固定答案"}
            t = time.perf_counter()
            out = golden.run_case(case, root=root)
            chat_ms.append((time.perf_counter() - t) * 1000.0)
            arch = out.get("arch") or {}
            d = Path((arch.get("publication") or {}).get("final_dir") or "")
            if d.is_dir():
                rj = d / "run.json"
                run_json_bytes.append(rj.stat().st_size if rj.is_file() else 0)
                got = [p for p in d.iterdir() if p.is_file()]
                files_n.append(len(got))
                artifact_bytes.append(sum(p.stat().st_size for p in got))
    finally:
        shutil.rmtree(root, ignore_errors=True)

    return {
        "schema": "meta_dgtf.super_agent.perf_baseline.v1",
        "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "pipeline_chat_ms": _summ(chat_ms),
        "plan_ms": _summ(plan_ms),
        "plan_per_call_ms": round(plan_only, 3),
        "run_json_bytes": _summ(run_json_bytes, 0),
        "artifact_files": _summ(files_n, 1),
        "artifact_bytes": _summ(artifact_bytes, 0),
        "cold_import_dgtf_arch_ms": _cold_import_ms("dgtf_super_agent.src.dgtf_arch"),
        "cold_import_backend_impls_ms": _cold_import_ms("dgtf_super_agent.src.backend_impls"),
        "app_dry_run_ms": _app_dry_ms(app_n),
    }


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Super Agent performance baseline")
    ap.add_argument("--chat-runs", type=int, default=30)
    ap.add_argument("--plan-runs", type=int, default=200)
    ap.add_argument("--app-runs", type=int, default=5)
    ap.add_argument("--json-out", default="")
    a = ap.parse_args(argv)
    out = bench(n_chat=a.chat_runs, n_plan=a.plan_runs, app_n=a.app_runs)
    text = json.dumps(out, ensure_ascii=False, indent=1)
    print(text)
    if a.json_out:
        p = ROOT / a.json_out
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text + "\n", encoding="utf-8")
        print("written:", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())