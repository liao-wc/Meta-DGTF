# -*- coding: utf-8 -*-
"""Map the engine's 11-layer contract onto SA execution components.

This is an architectural coverage table, not a runtime adapter. It tells the
SA which engine layer is represented where, and which are still gaps.
"""
from __future__ import annotations

from dgtf_engine.sa.arch.contracts import LAYERS

# engine layer id -> SA component(s)
SA_MAP = {
    "0": {"component": "dnt_calibration", "role": "红线/权限/不编造"},
    "1": {"component": "dnt_phase", "role": "五原语与三态证据"},
    "2": {"component": "action_governor.proposal", "role": "统一动作请求/审计"},
    "3": {"component": "autonomy.policy", "role": "目标选路与重试策略"},
    "4": {"component": "dnt_gate", "role": "need→证据门→完成判定"},
    "5": {"component": "action_governor._exec", "role": "工具执行/父子工具事件"},
    "6": {"component": "sa_core.run_core", "role": "collect/select/synthesize"},
    "7": {"component": "action_audit", "role": "哈希链审计"},
    "8": {"component": "dnt_gate/loop", "role": "结果证据与发布前校验"},
    "9": {"component": "autonomy.verifier/reviewer", "role": "验收/复核"},
    "10": {"component": "dnt_layer_attribution + memory", "role": "外部验证/归因留痕"},
}


def coverage() -> dict:
    rows = []
    for layer in LAYERS:
        lid = str(layer.get("id"))
        m = SA_MAP.get(lid) or {}
        rows.append({
            "layer": lid,
            "title": layer.get("title"),
            "engine_module": layer.get("module"),
            "sa_component": m.get("component") or "",
            "role": m.get("role") or "",
            "mapped": bool(m.get("component")),
        })
    missing = [r["layer"] for r in rows if not r["mapped"]]
    return {
        "schema": "sa_engine_layer_map_v1",
        "layers": rows,
        "mapped": len(rows) - len(missing),
        "total": len(rows),
        "missing": missing,
        "ok": not missing,
    }
