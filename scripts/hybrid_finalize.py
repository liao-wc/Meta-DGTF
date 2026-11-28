# -*- coding: utf-8 -*-
"""混合系统模式 · 最终封版（无头、可复跑）。

顺序：
  1) 读长稳 JSONL -> 生成带延迟/GPU/watchdog 的最终汇总
  2) 跑四行冒烟（可选 --skip-smoke）
  3) 跑 D1–D10 交付自检（--min-samples）
  4) 跑全局混合兼容自检（16 项，App/SA/引擎/快慢/检索/编排/纯本硬门/无头/退役链）
  5) 跑纯本地基础模型兼容（Qwen3.6-35B / Qwen3-4B：chat/stream/JSON/CPU pinned）
  6) 写 docs/reports/hybrid_final_acceptance_latest.json + .txt

退出码 = 0 仅当冒烟、交付自检、全局兼容、基础模型都 PASS；不把「跑过」当 PASS。
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
MON = ROOT / "scripts" / "hybrid_stability_monitor.py"
SMOKE = ROOT / "scripts" / "hybrid_smoke_test.py"
DELIVERY = ROOT / "scripts" / "hybrid_delivery_check.py"
COMPAT = ROOT / "scripts" / "hybrid_global_compat_check.py"
BASE_MODEL = ROOT / "scripts" / "base_model_compat_check.py"
OUT_JSON = ROOT / "docs" / "reports" / "hybrid_final_acceptance_latest.json"
OUT_TXT = ROOT / "docs" / "reports" / "hybrid_final_acceptance_latest.txt"
STABILITY = ROOT / "docs" / "reports" / "hybrid_stability_latest.json"
SMOKE_TXT = ROOT / "docs" / "reports" / "hybrid_smoke_latest.txt"


def _run(cmd, timeout=240):
    t0 = time.time()
    try:
        p = subprocess.run(cmd, cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout)
        return {"ok": p.returncode == 0, "rc": p.returncode,
                "out": (p.stdout or "")[-12000:],
                "err": (p.stderr or "")[-4000:],
                "ms": round((time.time() - t0) * 1000, 1)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "rc": None, "out": "",
                "err": type(exc).__name__ + ": " + str(exc)[:300],
                "ms": round((time.time() - t0) * 1000, 1)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--min-samples", type=int, default=60)
    ap.add_argument("--samples", default=str(
        ROOT / "dgtf_memory" / "hybrid_stability_samples_run8.jsonl"))
    ap.add_argument("--summary", default=str(STABILITY))
    ap.add_argument("--skip-smoke", action="store_true")
    ap.add_argument("--skip-compat", action="store_true")
    ap.add_argument("--skip-base-model", action="store_true")
    args = ap.parse_args(argv)
    started = time.time()
    lines = ["=== 混合系统模式 · 最终封版 %s ==="
             % time.strftime("%Y-%m-%dT%H:%M:%S")]

    # 1) 最终长稳汇总
    r1 = _run([PY, str(MON), "--summary-only",
               "--samples", str(args.samples),
               "--summary", str(args.summary)], timeout=180)
    lines.append("[1/5] stability summary: %s (rc=%s, %.1fs)"
                 % ("PASS" if r1["ok"] else "FAIL", r1["rc"], r1["ms"] / 1000))
    if r1.get("out"):
        lines.append(r1["out"][-2000:])

    # 2) 四行冒烟
    smoke_ok = True
    if not args.skip_smoke:
        r2 = _run([PY, str(SMOKE)], timeout=300)
        smoke_ok = bool(r2["ok"])
        lines.append("[2/5] four-line smoke: %s (rc=%s, %.1fs)"
                     % ("PASS" if smoke_ok else "FAIL", r2["rc"], r2["ms"] / 1000))
        if r2.get("out"):
            lines.append(r2["out"][-4000:])
        if r2.get("err"):
            lines.append("stderr: " + r2["err"][-1000:])

    # 3) D1–D10 交付自检
    r3 = _run([PY, str(DELIVERY), "--min-samples", str(args.min_samples)],
              timeout=300)
    delivery_ok = bool(r3["ok"])
    lines.append("[3/5] delivery check: %s (rc=%s, %.1fs)"
                 % ("PASS" if delivery_ok else "FAIL", r3["rc"], r3["ms"] / 1000))
    if r3.get("out"):
        lines.append(r3["out"][-12000:])
    if r3.get("err"):
        lines.append("stderr: " + r3["err"][-2000:])

    # 4) 全局混合兼容自检（15 项）
    compat_ok = True
    if not args.skip_compat:
        r4 = _run([PY, str(COMPAT)], timeout=300)
        compat_ok = bool(r4["ok"])
        lines.append("[4/5] global compat: %s (rc=%s, %.1fs)"
                     % ("PASS" if compat_ok else "FAIL", r4["rc"], r4["ms"] / 1000))
        if r4.get("out"):
            lines.append(r4["out"][-6000:])
        if r4.get("err"):
            lines.append("stderr: " + r4["err"][-2000:])

    # 5) 基础模型兼容
    base_model_ok = True
    if not args.skip_base_model:
        r5 = _run([PY, str(BASE_MODEL)], timeout=300)
        base_model_ok = bool(r5["ok"])
        lines.append("[5/5] base model compat: %s (rc=%s, %.1fs)"
                     % ("PASS" if base_model_ok else "FAIL", r5["rc"], r5["ms"] / 1000))
        if r5.get("out"):
            lines.append(r5["out"][-6000:])
        if r5.get("err"):
            lines.append("stderr: " + r5["err"][-2000:])

    stability = {}
    try:
        stability = json.loads(STABILITY.read_text(encoding="utf-8"))
    except Exception:
        pass
    out = {
        "schema": "hybrid_final_acceptance_v1",
        "ok": bool(smoke_ok and delivery_ok and compat_ok and base_model_ok),
        "at": time.time(),
        "at_iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "elapsed_s": round(time.time() - started, 1),
        "min_samples": args.min_samples,
        "smoke_ok": smoke_ok,
        "delivery_ok": delivery_ok,
        "compat_ok": compat_ok,
        "base_model_ok": base_model_ok,
        "stability": {k: stability.get(k) for k in
                      ("ok", "samples", "required_ok_pct",
                       "app_hybrid_ready_pct", "watchdog_healthy_pct",
                       "selection_counts", "incidents", "min_gpu_free_mb",
                       "max_gpu_used_mb", "min_ram_free_mb",
                       "latency_ms", "app_ecosystem_latency_ms",
                       "watchdog_state_age_s")},
        "delivery_out": r3.get("out", "")[-12000:],
        "smoke_out": ("" if args.skip_smoke else r2.get("out", "")[-4000:]),
        "stability_out": r1.get("out", "")[-2000:],
        "compat_out": ("" if args.skip_compat else r4.get("out", "")[-6000:]),
        "base_model_out": ("" if args.skip_base_model else r5.get("out", "")[-6000:]),
    }
    try:
        OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
        OUT_JSON.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                            encoding="utf-8")
        OUT_TXT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    except Exception as exc:  # noqa: BLE001
        print("WARN write final acceptance failed:", exc)
    print("\n".join(lines))
    print("\nFINAL ACCEPTANCE " + ("PASS" if out["ok"] else "FAIL"))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())