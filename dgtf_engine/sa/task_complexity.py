# -*- coding: utf-8 -*-
"""阶段三：任务复杂度评估 + 三档步骤规划（纯函数、零 LLM、零副作用）。

设计约束：
- 不改 dynamic_orchestrator 的既有模式（answer/fast_tool/native/stop），
  也不动固定 11 层架构流水线；本模块只输出「该走几步、每步做什么」的建议。
- 只看三个信号：变更文件数、是否跨模块、是否需要执行验证。
- 复杂档输出 DAG（有依赖边），简单/中档输出线性步骤；统一成 steps 列表。
- 判据有牙：每档步数固定（3/7/15），DAG 无环、无悬空依赖。
"""
from __future__ import annotations

from typing import Iterable

SIMPLE, MEDIUM, COMPLEX = "simple", "medium", "complex"
STEP_TARGET = {SIMPLE: 3, MEDIUM: 7, COMPLEX: 15}

# 模块前缀：判断「跨模块」用；两个不同前缀即视为跨模块。
MODULES = ("dgtf_app", "dgtf_engine", "scripts", "docs", "dgtf_super_agent", "tests")


def _norm(paths: Iterable[str]) -> list[str]:
    out = []
    for p in (paths or []):
        s = str(p).replace("\\", "/")
        while s.startswith("./"):
            s = s[2:]
        if s:
            out.append(s)
    return list(dict.fromkeys(out))


def module_of(path: str) -> str:
    s = str(path or "").replace("\\", "/")
    for m in MODULES:
        if s == m or s.startswith(m + "/"):
            return m
    return "other"


def assess_complexity(changed=None, need_validation: bool = False,
                      explicit: str = "") -> dict:
    """返回复杂度与三个信号。explicit 可强制档位（simple/medium/complex）。"""
    paths = _norm(changed)
    mods = sorted({module_of(p) for p in paths if module_of(p) != "other"})
    n = len(paths)
    if explicit in STEP_TARGET:
        tier = explicit
        reason = "explicit:" + explicit
    elif n >= 6 or (len(mods) >= 3 and need_validation):
        tier, reason = COMPLEX, "files>=6 or cross_module>=3+validation"
    elif n >= 2 or len(mods) >= 2 or need_validation:
        tier, reason = MEDIUM, "files>=2 or cross_module>=2 or validation"
    else:
        tier, reason = SIMPLE, "single_file_no_validation"
    return {
        "tier": tier,
        "reason": reason,
        "file_count": n,
        "modules": mods,
        "cross_module": len(mods) >= 2,
        "need_validation": bool(need_validation),
        "target_steps": STEP_TARGET[tier],
        "files": paths,
    }


def _steps_simple() -> list[dict]:
    return [
        {"id": "s1", "name": "读取", "depends": []},
        {"id": "s2", "name": "修改", "depends": ["s1"]},
        {"id": "s3", "name": "检查", "depends": ["s2"]},
    ]


def _steps_medium() -> list[dict]:
    return [
        {"id": "m1", "name": "读取相关文件", "depends": []},
        {"id": "m2", "name": "识别变更面", "depends": ["m1"]},
        {"id": "m3", "name": "制定改动计划", "depends": ["m2"]},
        {"id": "m4", "name": "执行改动", "depends": ["m3"]},
        {"id": "m5", "name": "跑映射门禁", "depends": ["m4"]},
        {"id": "m6", "name": "修复门禁失败", "depends": ["m5"]},
        {"id": "m7", "name": "复验并汇总", "depends": ["m6"]},
    ]


def _steps_complex() -> list[dict]:
    ids = ["c%02d" % i for i in range(1, 16)]
    names = [
        "读取全部相关文件", "划分模块边界", "识别跨模块契约", "列出风险点",
        "制定分阶段计划", "搭建验证基线", "改动模块A", "改动模块B",
        "并行跑单元测试", "并行跑静态检查", "合并冲突检测", "集成门禁",
        "失败回灌修复", "最终验收", "生成变更摘要",
    ]
    # DAG：7/8 可并行（都只依赖 6）；9/10 可并行（都依赖 7、8）
    deps = [
        [], ["c01"], ["c02"], ["c02", "c03"], ["c04"],
        ["c05"], ["c06"], ["c06"], ["c07", "c08"], ["c07", "c08"],
        ["c09", "c10"], ["c11"], ["c12"], ["c13"], ["c14"],
    ]
    return [{"id": ids[i], "name": names[i], "depends": deps[i]}
            for i in range(15)]


def plan_steps(assessment: dict) -> dict:
    """按复杂度产步骤计划，并自检：步数达标、依赖不悬空、DAG 无环。"""
    a = dict(assessment or {})
    tier = str(a.get("tier") or SIMPLE)
    if tier not in STEP_TARGET:
        tier = SIMPLE
    steps = {SIMPLE: _steps_simple, MEDIUM: _steps_medium,
             COMPLEX: _steps_complex}[tier]()
    ids = {s["id"] for s in steps}
    dangling = [d for s in steps for d in s["depends"] if d not in ids]

    # 拓扑排序检环
    indeg = {s["id"]: len(s["depends"]) for s in steps}
    nexts = {i: [] for i in ids}
    for s in steps:
        for d in s["depends"]:
            nexts[d].append(s["id"])
    queue = [i for i, n in indeg.items() if n == 0]
    order = []
    while queue:
        cur = queue.pop(0)
        order.append(cur)
        for nxt in nexts[cur]:
            indeg[nxt] -= 1
            if indeg[nxt] == 0:
                queue.append(nxt)
    acyclic = len(order) == len(steps)
    parallel = [sorted(set(s["depends"])) for s in steps if len(s["depends"]) >= 2]
    return {
        "tier": tier,
        "target_steps": STEP_TARGET[tier],
        "steps": steps,
        "topo_order": order,
        "parallel_points": len(parallel),
        "validation": {
            "ok": (len(steps) == STEP_TARGET[tier]) and not dangling and acyclic,
            "step_count_ok": len(steps) == STEP_TARGET[tier],
            "no_dangling": not dangling,
            "acyclic": acyclic,
            "dangling": dangling,
        },
    }


def decide(changed=None, need_validation: bool = False, explicit: str = "") -> dict:
    """一步到位：评估 + 规划。"""
    a = assess_complexity(changed, need_validation, explicit)
    p = plan_steps(a)
    return {"assessment": a, "plan": p,
            "ok": p["validation"]["ok"]}
