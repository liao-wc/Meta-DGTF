# -*- coding: utf-8 -*-
"""三种 traversal 的 pass 级设计计划（纯函数，不执行引擎）。

这是“先完成目标设计”的产物：
- 明确每条路径需要几次 pass、哪些层、依赖/重访；
- 标记引擎是否已支持（当前：ascend 等价共同骨架；descend/dialectic 未支持）；
- 不改变默认推理。
"""
from __future__ import annotations

POLICIES = ("ascend", "descend", "dialectic")

PASSES = {
    "ascend": [
        {"layer": "0", "role": "potential"},
        {"layer": "1", "role": "structure"},
        {"layer": "both", "role": "tension"},
        {"layer": "all", "role": "integration"},
    ],
    "descend": [
        {"layer": "1", "role": "seed"},
        {"layer": "0", "role": "descent"},
        {"layer": "both", "role": "tension"},
        {"layer": "all", "role": "integration"},
    ],
    "dialectic": [
        {"layer": "1", "role": "seed"},
        {"layer": "0", "role": "descent"},
        {"layer": "1", "role": "structure"},
        {"layer": "both", "role": "tension"},
        {"layer": "all", "role": "integration"},
    ],
}

ENGINE_SUPPORT = {
    "ascend": {"supported": True,
               "reason": "LayerScheduler 入口门控；默认 0→1→both→all 可执行"},
    "descend": {"supported": True,
                "reason": "LayerScheduler dialectic/descend 入口前缀 1→0；真实 pack effective_order 已验证 1→0→0→both→all"},
    "dialectic": {"supported": True,
                  "reason": "LayerScheduler + jump_stack/auto_reentry 支持重复 entry；真实 pack 已验证 1→0→0→1→both→all"},
}


def plan(policy: str) -> dict:
    p = str(policy or "")
    if p not in PASSES:
        return {"policy": "unknown", "passes": [], "engine_supported": False,
                "status": "unknown_policy", "note": "只支持 ascend/descend/dialectic"}
    supports = ENGINE_SUPPORT[p]
    return {"policy": p, "passes": list(PASSES[p]),
            "n_passes": len(PASSES[p]),
            "engine_supported": bool(supports["supported"]),
            "support_reason": supports["reason"],
            "executed": False,
            "status": "executable",
            "note": "pass 计划可执行化前，不冒充已执行"}

