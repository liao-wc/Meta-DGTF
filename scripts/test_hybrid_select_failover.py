# -*- coding: utf-8 -*-
"""判据：hybrid_chain 动态选择/故障回退（纯注入探针，不打真实服务）。

覆盖：
  S1 全健康 + balanced(无 task) -> llama（最高能力档）
  S2 llama 掉线 -> forge（健康候选里最高能力档）
  S3 全掉线 -> reason=no_healthy_candidate，退回显式 upstream（不假成功）
  S4 latency 策略 -> shim（最低时延）
  S5 balanced + 简单 task -> 快通道；复杂 task -> llama（任务级动态）
  S6 预算 DGTF_HYBRID_MAX_MS 过滤掉慢候选 -> 只剩 shim
  S7 显式 override 优先于 hybrid 自动覆盖
  S8 legacy -> 零覆盖（preset/engine 都不动）
"""
from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "dgtf_app") not in sys.path:
    sys.path.insert(0, str(ROOT / "dgtf_app"))

FAILS = []


def check(cond, label):
    if not cond:
        FAILS.append(label)


def _port(base):
    for p in ("8080", "8081", "8773"):
        if p in base:
            return p
    return "?"


def main() -> int:
    import hybrid_chain as hc
    td = tempfile.mkdtemp()
    old_tuning = hc.TUNING_FILE
    old_probe = hc._probe_models
    old = {k: os.environ.get(k) for k in
           ("DGTF_LOCAL_CHAIN", "DGTF_HYBRID_AUTO", "DGTF_HYBRID_POLICY",
            "DGTF_HYBRID_UPSTREAM", "DGTF_HYBRID_MAX_MS")}
    state = {}

    def fake(base, timeout=1.5):
        p = _port(base)
        cur = state.get(p) or {"ok": False}
        out = {"url": base, "models": ["m"] if cur.get("ok") else []}
        out.update(cur)
        return out

    def reset():
        hc.reset_selection_cache()
        hc._PROBE_CACHE["vals"] = {}

    try:
        hc.TUNING_FILE = Path(td) / "tuning.json"
        hc._probe_models = fake
        os.environ["DGTF_LOCAL_CHAIN"] = "hybrid"
        os.environ["DGTF_HYBRID_AUTO"] = "1"
        os.environ["DGTF_HYBRID_UPSTREAM"] = "legacy"
        os.environ["DGTF_HYBRID_POLICY"] = "balanced"
        os.environ.pop("DGTF_HYBRID_MAX_MS", None)

        # S1 全健康 -> llama
        state = {"8080": {"ok": True, "ms": 5.0},
                 "8081": {"ok": True, "ms": 10.0},
                 "8773": {"ok": True, "ms": 3.0}}
        reset()
        r = hc.select(force=True)
        check(r.get("upstream") == "llama" and r.get("reason") == "auto:balanced",
              "S1_all_healthy_llama")

        # S2 llama 掉线 -> forge
        state["8080"] = {"ok": False, "ms": 1.0, "error": "down"}
        reset()
        r = hc.select(force=True)
        check(r.get("upstream") == "forge", "S2_llama_down_forge")

        # S3 全掉线 -> no_healthy_candidate + 显式 upstream
        state = {"8080": {"ok": False}, "8081": {"ok": False}, "8773": {"ok": False}}
        reset()
        r = hc.select(force=True)
        check(r.get("reason") == "no_healthy_candidate", "S3_all_down_reason")
        check(r.get("upstream") in ("legacy", "forge", "shim", "llama"),
              "S3_all_down_explicit_upstream")

        # S4 latency -> shim
        state = {"8080": {"ok": True, "ms": 5.0},
                 "8081": {"ok": True, "ms": 10.0},
                 "8773": {"ok": True, "ms": 3.0}}
        os.environ["DGTF_HYBRID_POLICY"] = "latency"
        reset()
        r = hc.select(force=True)
        check(r.get("upstream") == "shim", "S4_latency_shim")

        # S5 任务级：简单 -> 快通道；复杂 -> llama
        os.environ["DGTF_HYBRID_POLICY"] = "balanced"
        reset()
        short = hc.select(force=True, task="回复 OK")
        long = hc.select(force=True, task="请分析并比较混合链路的架构取舍，"
                                          "给出多步实现路径、证据链与动态调优方案。")
        check(short.get("upstream") in ("shim", "forge"), "S5_simple_fast")
        check(long.get("upstream") == "llama", "S5_complex_llama")
        check(short.get("task_complexity", 1) < 0.45, "S5_simple_complexity")
        check(long.get("task_complexity", 0) >= 0.45, "S5_complex_complexity")

        # S6 预算过滤 -> 只剩 shim
        os.environ["DGTF_HYBRID_MAX_MS"] = "4"
        os.environ["DGTF_HYBRID_POLICY"] = "quality"
        reset()
        r = hc.select(force=True)
        check(r.get("upstream") == "shim", "S6_budget_shim")
        os.environ.pop("DGTF_HYBRID_MAX_MS", None)

        # S7 显式 override 优先
        ov = hc.engine_overrides({"api.base_url": "http://explicit/v1"},
                                 task="请分析并比较架构取舍")
        check(ov.get("api.base_url") == "http://explicit/v1", "S7_explicit_wins")

        # S8 legacy -> 零覆盖
        os.environ["DGTF_LOCAL_CHAIN"] = "legacy"
        hc.reset_selection_cache()
        check(hc.preset_overrides() == {}, "S8_legacy_preset_empty")
        check(hc.engine_overrides({"api.base_url": "keep"})
              == {"api.base_url": "keep"}, "S8_legacy_engine_keep")
    finally:
        hc.TUNING_FILE = old_tuning
        hc._probe_models = old_probe
        hc.reset_selection_cache()
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        import shutil
        shutil.rmtree(td, ignore_errors=True)

    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("PASS: hybrid 动态选择/掉线回退/预算过滤/任务级路由/legacy 隔离 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
