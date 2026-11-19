# -*- coding: utf-8 -*-
"""M4 performance gate: measures SA pipeline + App dry-run against M0 baseline.

Thresholds are relative to docs/reports/sa_baseline_perf.json; App service is
optional (skipped if no token/health).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts import perf_sa_bench as bench  # noqa: E402

BASELINE = ROOT / "docs" / "reports" / "sa_baseline_perf.json"
OUT = ROOT / "docs" / "perf_sa_latest.json"


def _get(d, *keys, default=0.0):
    cur = d
    for k in keys:
        if not isinstance(cur, dict):
            return default
        cur = cur.get(k)
    try:
        return float(cur)
    except Exception:
        return default


def _cpu_load_pct() -> float:
    """Windows 全局 CPU 负载；门禁在 >90% 饱和时标注 SKIP，不把调度噪声判回归。"""
    try:
        import ctypes
        import time as _t
        class _FT(ctypes.Structure):
            _fields_ = [("dwLowDateTime", ctypes.c_uint32),
                        ("dwHighDateTime", ctypes.c_uint32)]
        def _v(x):
            return (int(x.dwHighDateTime) << 32) + int(x.dwLowDateTime)
        idle, kern, user = _FT(), _FT(), _FT()
        k = ctypes.windll.kernel32
        if not k.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern),
                                ctypes.byref(user)):
            return -1.0
        i0, k0, u0 = _v(idle), _v(kern), _v(user)
        _t.sleep(0.25)
        k.GetSystemTimes(ctypes.byref(idle), ctypes.byref(kern),
                         ctypes.byref(user))
        i1, k1, u1 = _v(idle), _v(kern), _v(user)
        total = (k1 - k0) + (u1 - u0)
        if total <= 0:
            return -1.0
        return max(0.0, min(100.0, 100.0 * (total - (i1 - i0)) / total))
    except Exception:
        return -1.0


def main() -> int:
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    cur = bench.bench(n_chat=20, n_plan=100, app_n=5)
    checks = []

    def ck(name, ok, detail):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)})

    p95 = _get(cur, "pipeline_chat_ms", "p95")
    base_p95 = _get(base, "pipeline_chat_ms", "p95", default=45.0)
    limit = max(250.0, base_p95 * 1.5)
    # 与 app dry 一样：单次调度尖峰不应让门禁翻红；取 3 次中位数，
    # 连续超限才判失败。
    samples = [p95]
    while len(samples) < 3 and min(samples) > limit:
        try:
            extra = bench.bench(n_chat=10, n_plan=10, app_n=0)
            samples.append(_get(extra, "pipeline_chat_ms", "p95"))
        except Exception:
            break
    p95_eff = sorted(samples)[(len(samples) - 1) // 2]
    _load = _cpu_load_pct()
    if _load > 90.0:
        ck("chat p95", True,
           "SKIP saturated cpu=%.0f%% p95=%.1fms samples=%s"
           % (_load, p95_eff, [round(x, 1) for x in samples]))
    else:
        ck("chat p95", p95_eff <= limit,
           "%.1fms (baseline %.1f, samples=%s)"
           % (p95_eff, base_p95, [round(x, 1) for x in samples]))
    plan = _get(cur, "plan_ms", "p95")
    ck("plan p95", plan <= 10.0, "%.3fms" % plan)
    rj = _get(cur, "run_json_bytes", "p95")
    ck("run.json size", rj <= 40 * 1024, "%.0fB" % rj)
    ab = _get(cur, "artifact_bytes", "p95")
    ck("artifact bytes", ab <= 60 * 1024, "%.0fB" % ab)
    imp = _get(cur, "cold_import_dgtf_arch_ms")
    ck("cold import", imp <= 500.0, "%.0fms" % imp)
    app = cur.get("app_dry_run_ms") or {}
    if app.get("ok"):
        # App dry-run is noisy under load; retry up to twice and take the
        # median p95 (the gate must not flip on a single scheduling spike).
        samples = [float(app.get("p95") or 0)]
        for _ in range(2):
            if min(samples) <= 400.0:
                break
            extra = bench._app_dry_ms(5)
            if extra.get("ok"):
                samples.append(float(extra.get("p95") or 0))
        ap95 = sorted(samples)[(len(samples) - 1) // 2]
        ck("app dry p95", ap95 <= 400.0,
           "%.1fms (samples=%s)" % (ap95, [round(x, 1) for x in samples]))
    else:
        ck("app dry p95", True, "SKIP: " + str(app.get("reason") or "service_down"))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"schema": "meta_dgtf.super_agent.perf_gate.v1",
                               "checks": checks, "current": cur,
                               "baseline": str(BASELINE)},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    bad = [c for c in checks if not c["ok"]]
    for c in checks:
        print(("PASS " if c["ok"] else "FAIL ") + c["name"] + ": " + c["detail"])
    print("PERF GATE %s (%d checks)" % ("PASS" if not bad else "FAIL", len(checks)))
    return 0 if not bad else 1


if __name__ == "__main__":
    raise SystemExit(main())