# -*- coding: utf-8 -*-
"""引擎内集成桥：统一 oracle 决策审计、在线校准、预算档与运行锁入口。"""
from __future__ import annotations

import os
from pathlib import Path


BUDGET_TIERS = {"low": (120000, 5.0), "medium": (400000, 10.0),
                "high": (900000, 20.0)}


def budget_limits(tier: str | None = None) -> dict:
    t = str(tier or os.environ.get("DGTF_BUDGET_TIER") or "medium").lower()
    tokens, minutes = BUDGET_TIERS.get(t, BUDGET_TIERS["medium"])
    return {"tier": t if t in BUDGET_TIERS else "medium",
            "max_tokens": tokens, "max_minutes": minutes}


def enrich_oracle_panel(result: dict) -> dict:
    """把任务+状态决策写进 pack.oracle_panel，便于审计。"""
    if not isinstance(result, dict):
        return result
    try:
        from dgtf_super_agent.src.dgtf_v2_port.dgtf_oracle import DGTFOracle
        o = DGTFOracle()
        ch = o.choose_fused_with_probe(result, refresh=False)
        jump = o.choose_jump(result)
        op = result.get("oracle_panel") or {}
        op.update({"task_family": ch.get("task_family"),
                   "state_family": ch.get("state_family"),
                   "agreement": ch.get("agreement"),
                   "action": ch.get("action"),
                   "chosen_family": ch.get("family"),
                   "policy": jump.get("policy"),
                   "path": jump.get("path"),
                   "subgoal": ch.get("subgoal") or {},
                   "probe": ch.get("probe") or {},
                   "probe_applied": bool(ch.get("probe_applied")),
                   "need": (ch.get("subgoal") or {}).get("need")})
        result["oracle_panel"] = op
        result["oracle_decision_audit"] = ch
        result["oracle_jump_audit"] = jump
        from dgtf_super_agent.src.dgtf_v2_port.audit_stages import audit_runtime, audit_pre_output
        _st = result.get("audit_stages") if isinstance(result.get("audit_stages"), dict) else {}
        _st.update({"runtime": audit_runtime(result),
                    "pre_output": audit_pre_output(result)})
        result["audit_stages"] = _st
        try:
            # 设计：输出调度层默认实际生效（hybrid），不再默认 shadow。
            # 需要旧行为时显式 DGTF_OUTPUT_SCHEDULER=shadow。
            _mode = str(os.environ.get("DGTF_OUTPUT_SCHEDULER") or "hybrid").lower()
            result["output_scheduler_mode"] = _mode
            if _mode != "off":
                from dgtf_super_agent.src.dgtf_v2_port.output_scheduler import schedule as _osch, dispatch as _odisp
                result["output_schedule"] = _osch(result)
                _omode = str(os.environ.get("DGTF_OUTPUT_MODE") or "hybrid").lower()
                result["output_mode"] = _omode
                result["output_dispatch"] = _odisp(result, _omode)
                if _omode in ("full", "replace", "hybrid"):
                    result["output_mode_applied"] = _omode
        except Exception:  # noqa: BLE001
            pass
        try:
            if str(os.environ.get("DGTF_SKIP_EXTERNAL", "0")).strip().lower() in ("1", "on", "yes", "true"):
                raise RuntimeError("external_validation_skipped")
            from dgtf_super_agent.src.dgtf_v2_port.external_pipeline import validate_at_generation as _ext_pipeline
            _ext_pipeline(result)
        except Exception:  # noqa: BLE001
            try:
                from dgtf_super_agent.src.dgtf_v2_port.external_validation import auto_validate as _aev
                result["external_validation"] = _aev(result)
            except Exception:  # noqa: BLE001
                pass
    except Exception:  # noqa: BLE001
        pass
    return result


def learn_from_result(result: dict) -> dict:
    """收敛结果作为弱反馈更新在线权重；幂等按 pack id。"""
    if not isinstance(result, dict):
        return {"updated": False}
    try:
        from dgtf_super_agent.src.dgtf_v2_port.dgtf_oracle import DGTFOracle
        o = DGTFOracle()
        sig = str(result.get("id") or result.get("question") or "")[:200]
        p = o.state_path
        try:
            import json
            old = json.loads(p.read_text(encoding="utf-8")) if p.is_file() else {}
        except Exception:  # noqa: BLE001
            old = {}
        if sig and old.get("last_sig") == sig:
            return {"updated": False, "reason": "duplicate"}
        out = o.observe_result(result)
        if out.get("updated"):
            try:
                import json
                st = json.loads(p.read_text(encoding="utf-8"))
                st["last_sig"] = sig
                p.write_text(json.dumps(st, ensure_ascii=False, indent=2), encoding="utf-8")
            except Exception:  # noqa: BLE001
                pass
        return out
    except Exception as e:  # noqa: BLE001
        return {"updated": False, "error": str(e)}
