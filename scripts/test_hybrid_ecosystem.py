# -*- coding: utf-8 -*-
"""判据：Meta-DGTF 纯本地混合生态 · 部署兼容 + 动态调优 + SA 技能接线。

覆盖：
  S1 legacy 默认零变化（preset/engine 覆盖都为空）
  S2 DGTF_HYBRID_AUTO 动态选上游（quality / latency / 预算回退）
  S3 hybrid 覆盖进真实任务路径（engine_overrides 显式优先）
  S4 兼容矩阵：legacy 必需件只卡 legacy；hybrid 单独列 hybrid_blocking
  S5 tune() 只写读数，不改环境；动作可审计
  S6 WorkBuddy 技能只读执行 / 路径越界 / 发布拒执行 / schema
  S7 SA 工具面默认不注册；WB_SKILLS_SA=1 才出现且发布被 validate 拦住
  S8 真实入口：server / api / engine_runner / app_tools 源码接线
  S9 变异体：全通道不可用时不得报 ready
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

FAILS = []


def check(cond, label):
    if not cond:
        FAILS.append(label)


def _snap(mode="hybrid", forge=True, llama=True, gpu=True, legacy=True):
    return {
        "at": time.time(), "mode": mode, "auto": False, "policy": "quality",
        "selection": {"upstream": "llama" if llama else "legacy",
                      "base_url": "http://127.0.0.1:8080/v1",
                      "reason": "explicit"},
        "contract": {"ok": True, "n_layers": 11},
        "services": {
            "inference_8772": {"ok": legacy, "status": "ready"},
            "shim_8773": {"ok": legacy, "models": ["local"] if legacy else []},
            "forge_8081": {"ok": forge, "models": ["local"] if forge else []},
            "llama_8080": {"ok": llama,
                           "models": ["qwen3.6-35b-a3b"] if llama else []},
            "ollama_11434": {"ok": bool(llama or forge),
                              "models": ["qwen3:4b-instruct-cpu"]
                              if (llama or forge) else []},
        },
        "retrieval": {"available": gpu, "effective_device":
                      "cuda" if gpu else "cpu", "gpu_ok": gpu},
        "orchestration": {"available": True, "version": "0.1.0"},
        "dnt": {"available": True, "enabled": True},
        "skills": {"ok": True, "n_tools": 9, "available": {},
                   "publish_requires_confirm": ["wb_publish",
                                                "wb_cloud_service"]},
        "token_router": {"ok": True, "enabled": False, "selected": "baseline"},
        "adapters": {"ok": True, "total": 3, "by_role": {"judge": 1},
                     "selected_judge": "adapter_dgtf_judge_05b_v3",
                     "selected_selfcheck": "adapter_dgtf_selfcheck_05b_v8b"},
        "error_correction": {"ok": True}, "audit_recorder": {"ok": True,
                                                            "enabled": False},
        "paths": {},
    }


def main() -> int:
    import dgtf_app.hybrid_chain as hc
    import dgtf_app.hybrid_ecosystem as we
    from dgtf_super_agent.src import workbuddy_skills as ws
    from dgtf_super_agent.src.dgtf_arch import app_tools

    old = {k: os.environ.get(k) for k in
           ("DGTF_LOCAL_CHAIN", "DGTF_HYBRID_AUTO", "DGTF_HYBRID_UPSTREAM",
            "DGTF_HYBRID_POLICY", "DGTF_HYBRID_MAX_MS", "WB_SKILLS_SA")}
    old_probe = hc._probe_models
    old_tune = hc.TUNING_FILE
    try:
        # S1 legacy 默认零变化
        os.environ.pop("DGTF_LOCAL_CHAIN", None)
        os.environ.pop("DGTF_HYBRID_AUTO", None)
        hc.reset_selection_cache()
        check(hc.mode() == "legacy", "S1_mode_legacy")
        check(hc.preset_overrides() == {}, "S1_preset_empty")
        check(hc.engine_overrides({"api.base_url": "keep"})
              == {"api.base_url": "keep"}, "S1_explicit_kept")

        # S2 动态选上游
        td = tempfile.mkdtemp()
        hc.TUNING_FILE = Path(td) / "hc.json"
        hc._probe_models = lambda base, timeout=1.5: (
            {"ok": True, "ms": {"8080": 800, "8081": 60, "8773": 20}[
                next(x for x in ("8080", "8081", "8773") if x in base)],
             "models": ["m"], "url": base}
            if any(x in base for x in ("8080", "8081", "8773"))
            else {"ok": False, "ms": 1, "error": "no", "url": base})
        os.environ["DGTF_LOCAL_CHAIN"] = "hybrid"
        os.environ["DGTF_HYBRID_AUTO"] = "1"
        os.environ["DGTF_HYBRID_POLICY"] = "quality"
        hc.reset_selection_cache()
        sel = hc.select(force=True)
        check(sel["upstream"] == "llama", "S2_quality_llama")
        os.environ["DGTF_HYBRID_POLICY"] = "latency"
        hc.reset_selection_cache()
        check(hc.select(force=True)["upstream"] == "shim", "S2_latency_shim")
        os.environ["DGTF_HYBRID_POLICY"] = "quality"
        os.environ["DGTF_HYBRID_MAX_MS"] = "10"
        hc.reset_selection_cache()
        bad = hc.select(force=True)
        check(bad["reason"] == "no_healthy_candidate", "S2_budget_fallback")
        check(bad["upstream"] == "legacy", "S2_fallback_explicit")
        os.environ.pop("DGTF_HYBRID_MAX_MS", None)

        # S3 hybrid 覆盖进任务路径
        os.environ.pop("DGTF_HYBRID_AUTO", None)
        os.environ["DGTF_HYBRID_UPSTREAM"] = "llama"
        hc.reset_selection_cache()
        ov = hc.engine_overrides({})
        check(ov.get("api.base_url", "").endswith(":8080/v1"), "S3_llama_base")
        check(ov.get("api.default_model") == "qwen3.6-35b-a3b", "S3_model")
        ov2 = hc.engine_overrides({"api.base_url": "custom"})
        check(ov2.get("api.base_url") == "custom", "S3_explicit_wins")
        os.environ["DGTF_HYBRID_UPSTREAM"] = "legacy"
        hc.reset_selection_cache()
        check("8081" in hc.engine_overrides({}).get("api.base_url", ""),
              "S3_forge_base")

        # S4 兼容矩阵
        ok = we.compatibility(_snap())
        check(ok["legacy_ready"] and ok["hybrid_ready"] and ok["sa_ready"],
              "S4_all_ready")
        check(ok["blocking"] == [], "S4_no_blocking")
        leg = we.compatibility(_snap(mode="legacy", forge=False))
        check(leg["legacy_ready"] is True, "S4_legacy_ready_without_forge")
        check(leg["blocking"] == [], "S4_legacy_not_blocked")
        check("forge_8081" in leg["hybrid_blocking"], "S4_hybrid_blocking")
        down = we.compatibility(_snap(forge=False, llama=False, gpu=False,
                                      legacy=False))
        # 快通道 Ollama 也同时不可用
        down = we.compatibility({**_snap(forge=False, llama=False, gpu=False,
                                         legacy=False),
                                 "services": {**_snap(forge=False, llama=False,
                                                      gpu=False,
                                                      legacy=False)["services"],
                                              "ollama_11434": {"ok": False,
                                                               "models": []}}})
        check(down["legacy_ready"] is False, "S9_mutant_not_ready")
        check("forge_8081" in down["blocking"]
              or "ollama_11434" in down["blocking"], "S9_mutant_blocking")

        # S5 tune 只写读数
        os.environ["DGTF_WB_ECOSYSTEM_TUNING_PATH"] = str(Path(td) / "we.json")
        os.environ.pop("DGTF_HYBRID_AUTO", None)
        os.environ["DGTF_HYBRID_UPSTREAM"] = "llama"
        hc.reset_selection_cache()
        plan = we.tune(_snap(), persist=True)
        p = Path(os.environ["DGTF_WB_ECOSYSTEM_TUNING_PATH"])
        check(p.is_file(), "S5_plan_persisted")
        check(json.loads(p.read_text(encoding="utf-8"))["schema"]
              == "hybrid_ecosystem_tuning_v1", "S5_schema")
        ids = [a["id"] for a in plan["actions"]]
        check("upstream" in ids and "token_router" in ids
              and "workbuddy_skills" in ids, "S5_actions")
        check(os.environ.get("WB_SKILLS_SA") in (None, "0", ""),
              "S5_no_env_mutation")

        # S6 技能执行
        f = ROOT / "tmp" / ("wb_test_%d.md" % int(time.time()))
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text("部署验证 SA-本地混合 AI 系统", encoding="utf-8")
        audit = Path(td) / "audit.jsonl"
        os.environ["DGTF_WB_AUDIT_PATH"] = str(audit)
        r = ws.execute("wb_office", path=str(f))
        check(r.get("ok") and "SA-本地混合" in r.get("text", ""), "S6_read_text")
        check(ws.execute("wb_office", path="C:/Windows/win.ini").get("error")
              == "path_outside_workspace", "S6_path_guard")
        pub = ws.execute("wb_publish", project="x")
        check(pub.get("ok") is False
              and pub.get("error") == "requires_user_confirm", "S6_publish_block")
        check(len(ws.openai_tools()) == len(ws.TOOLS) >= 9, "S6_schema_all")
        check(audit.is_file() and
              len(audit.read_text(encoding="utf-8").splitlines()) >= 3,
              "S6_audit_persisted")

        # S7 SA 工具面门控
        os.environ.pop("WB_SKILLS_SA", None)
        check(app_tools.workbuddy_tools() == [], "S7_gate_off")
        missing = app_tools.validate_tool_call("wb_office", {})
        check(missing.get("ok") is False, "S7_validate_requires_arg")
        os.environ["WB_SKILLS_SA"] = "1"
        try:
            wbt = app_tools.workbuddy_tools()
            check(len(wbt) == 9, "S7_gate_on")
            good = app_tools.validate_tool_call("wb_office", {"path": str(f)})
            check(good.get("ok") is True, "S7_validate_path_ok")
            blocked = app_tools.validate_tool_call("wb_publish", {"project": "x"})
            check(blocked.get("ok") is False
                  and blocked.get("error") == "requires_user_confirm",
                  "S7_validate_publish_block")
        finally:
            os.environ.pop("WB_SKILLS_SA", None)

        # S8 真实入口
        src = (ROOT / "dgtf_app" / "engine_runner.py").read_text(
            encoding="utf-8", errors="replace")
        check("hybrid_chain" in src and "engine_overrides(" in src,
              "S8_engine_wiring")
        server = (ROOT / "dgtf_app" / "server.py").read_text(
            encoding="utf-8", errors="replace")
        check("/api/self/hybrid_ecosystem" in server, "S8_status_api")
        check("workbuddy_tools" in (ROOT / "dgtf_super_agent" / "src"
                                    / "dgtf_arch" / "app_tools.py").read_text(
            encoding="utf-8", errors="replace"), "S8_sa_tool_gate")
    finally:
        hc._probe_models = old_probe
        hc.TUNING_FILE = old_tune
        hc.reset_selection_cache()
        we.reset_cache()
        for k, v in old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        os.environ.pop("DGTF_WB_ECOSYSTEM_TUNING_PATH", None)
        os.environ.pop("DGTF_WB_AUDIT_PATH", None)
        try:
            for p in (ROOT / "tmp").glob("wb_test_*.md"):
                p.unlink()
        except OSError:
            pass

    if FAILS:
        print("FAIL:", ",".join(FAILS))
        return 1
    print("PASS: Meta-DGTF 混合生态兼容/动态调优/技能接线/变异体 全部通过")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
