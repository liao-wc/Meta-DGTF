# -*- coding: utf-8 -*-
"""Super Agent 治理层：为 DSH 执行构建治理上下文。"""
from __future__ import annotations

import os
import re
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

RULES = (
    "【Super Agent 治理层】\n"
    "你是由 Super Agent 治理层下发任务的 DSH 执行代理。请遵守：\n"
    "1. 先明确目标、范围与验收标准；信息不足时先问，不臆造。\n"
    "2. 优先用工具获取事实；文件/命令/网页结果必须作为依据。\n"
    "3. 遵守工作区、权限与安全限制；危险操作先说明并等待确认。\n"
    "4. 完成修改或结论后先自检/验证，再给最终答复。\n"
    "5. 保持当前 DSH 会话，不自行另开新会话或分叉上下文。\n"
    "6. 不重复读取同一文件、不重复调用相同工具；证据足够就收敛。\n"
    "7. 最终用简体中文给出：做了什么、验证结果、未解决项。\n"
    "8. 需要 DGTF 引擎/门控验证/长期记忆时，可先运行：\n"
    "   python scripts/dgtf_tool.py list\n"
    "   再按返回的工具命令调用（verify/engine/memory）。\n"
) 


def _safe(text, limit=600):
    s = str(text or "")
    s = re.sub(r"(?i)(bearer\s+)[A-Za-z0-9._\-]+", r"\1***", s)
    s = re.sub(r"sk-[A-Za-z0-9]{8,}", "sk-***", s)
    s = re.sub(r"(?i)(api[_-]?key|token|secret|password)\s*[:=]\s*\S+",
               r"\1=***", s)
    return s[:limit]


def classify(task):
    low = str(task or "").lower()
    if any(k in low for k in ("修改", "编辑", "写入", "创建", "重构", "修复",
                              "文件", "代码", "运行", "执行", "命令", "脚本")):
        return "执行型"
    if any(k in low for k in ("分析", "比较", "研究", "评估", "方案", "设计")):
        return "分析型"
    if any(k in low for k in ("最新", "今天", "新闻", "价格", "实时")):
        return "时效型"
    return "问答型"


def _memory_block(task):
    try:
        from dgtf_super_agent.src.global_memory import GlobalMemory
        rows = GlobalMemory(PROJECT_ROOT).recall(task, limit=3)
    except Exception:
        rows = []
    skill_text = ""
    try:
        from dgtf_super_agent.src import skill_lifecycle as _sl
        skill_text = _sl.prompt_block(task)
    except Exception:
        skill_text = ""
    fail_text = ""
    try:
        from dgtf_super_agent.src import failure_reflection as _fr
        fail_text = _fr.prompt_block(task)
    except Exception:
        fail_text = ""
    if not rows and not skill_text and not fail_text:
        return "", 0
    lines = []
    for i, r in enumerate(rows, 1):
        t = _safe(r.get("task"), 120)
        a = _safe(r.get("answer"), 260)
        if not (t or a):
            continue
        lines.append("%d. 任务：%s\n   结论：%s" % (i, t or "-", a or "-"))
    mem = ("【长期记忆参考（只作提示，需重新验证）】\n" + "\n".join(lines) + "\n") if lines else ""
    return ((mem + skill_text + fail_text),
            (len(lines) + (1 if skill_text else 0) + (1 if fail_text else 0)))


def build(task, root=None):
    task = str(task or "").strip()
    route = classify(task)
    mem, mem_n = _memory_block(task)
    budget = {}
    try:
        from dgtf_engine.sa.llm import budget_stats
        budget = budget_stats()
    except Exception:
        budget = {}
    parts = [RULES]
    parts.append("【治理路由】任务类型：%s；执行体：当前 DSH 会话。\n" % route)
    if mem:
        parts.append(mem + "\n")
    parts.append(
        "【成本与验证边界】\n"
        "- 不重复读取/重复调用；证据充分就收敛。\n"
        "- 有修改必须给出验证证据；无修改说明无需改动。\n"
        "- 结果需可审计：做了什么、验证结果、未解决项。\n")
    parts.append("任务：\n" + task)
    prompt = "\n".join(parts)
    meta = {
        "governance": "super-agent-v2",
        "route": route,
        "memory_hits": int(mem_n),
        "prompt_chars": len(prompt),
        "budget": budget,
    }
    return {"prompt": prompt, "meta": meta}
