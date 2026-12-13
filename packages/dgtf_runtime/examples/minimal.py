# -*- coding: utf-8 -*-
"""DGTF runtime · 最小示例（离线可跑，不调用任何 API）。

运行::

    python packages/dgtf_runtime/examples/minimal.py

它用四个纯函数模拟 0 → 1 → both → all：
- potential：摊开 3 个方面；
- converge(stage=1)：给 2 个三态答案；
- tension：保留 1 条 defeated、1 条 undecided；
- converge(stage=all)：给闭合包（含 not_do / residual_risks）。

真实接入时把这四个函数换成调 LLM 的实现即可（见 adapters/openai_compat.py）。
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(
    os.path.abspath(__file__)))))

from dgtf_runtime import DGTFRuntime, HookContext  # noqa: E402


def potential(ctx: HookContext, **_) -> dict:
    return {"aspects": ["成本", "质量", "可维护性"], "suspensions": []}


def converge(ctx: HookContext, **kw) -> dict:
    if ctx.stage == "1":
        return {
            "answers": [
                {"label": "decidable", "text": "先做只读审计",
                 "citations": ["repo:contracts.py"]},
                {"label": "undecidable", "text": "是否重构调度",
                 "citations": []},
            ],
            "coverage": 0.5,
            "debt_set": ["调度重构的收益未测"],
        }
    return {
        "decision": "先落地只读审计，暂不重构调度",
        "actions": [{
            "owner": "lead",
            "deadline": "2026-12-21",
            "acceptance": "三份审计文档 + 补丁建议",
            "rollback": "删除 docs/plans 新增目录即可",
        }],
        "not_do": ["不改生产引擎", "不改 README"],
        "residual_risks": ["张力仍只停留在布尔信号"],
        "provenance": ["0:aspects", "1:answers", "both:argument_graph"],
        "confidence": 0.7,
    }


def tension(ctx: HookContext, **kw) -> dict:
    return {
        "claims": ["只读审计够不够", "是否直接改代码"],
        "defeated": ["直接改代码（无回滚证据）"],
        "undecided": ["审计后是否进入实现"],
        "score": 0.62,
        "synthesis": "先审计、再决定是否实现",
    }


def main() -> int:
    rt = DGTFRuntime({"potential": potential, "converge": converge,
                      "tension": tension}, retry_max=1)
    result = rt.run("是否直接改生产引擎？", {"route": ["0", "1", "both", "all"]})
    print(json.dumps(result.to_dict(), ensure_ascii=False, indent=2))
    return 0 if result.ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
