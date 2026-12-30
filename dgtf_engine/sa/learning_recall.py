# -*- coding: utf-8 -*-
"""Recall layer: know what has been learned and whether it can be used.

Answers learning-progress and applicability questions from the persisted facts,
skills, deep-code notes and stage ledger. No new learning is triggered here.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _load(path: Path) -> dict:
    try:
        d = json.loads(path.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def facts() -> dict:
    return _load(ROOT / "dgtf_memory" / "self" / "learning_facts.json").get("facts") or {}


def snapshot() -> dict:
    f = facts()
    domains = {}
    for k in f:
        d = k.split(".", 1)[0]
        domains[d] = domains.get(d, 0) + 1
    try:
        from dgtf_engine.sa import learning_agenda as la
        st = la.status()
    except Exception:
        st = {}
    try:
        from dgtf_engine.sa import skill_lifecycle as sl
        skills = sl.summary(100).get("skills") or []
    except Exception:
        skills = []
    try:
        from dgtf_engine.sa import deep_code as dc
        deeps = list((dc._load().get("modules") or {}).keys())
    except Exception:
        deeps = []
    return {"facts": len(f), "domains": domains, "stage": st.get("stage") or {},
            "stages": st.get("stages") or [], "skills": [
                {"name": s.get("name"), "status": s.get("status"),
                 "success": s.get("success_count")} for s in skills],
            "deep_modules": deeps,
            "reports": {"project": "docs/reports/SA项目全貌学习_20261123.md",
                        "code": "docs/reports/SA底层代码学习_20261123.md",
                        "deep": "docs/reports/SA底层原理深读_20261123.md"}}


def _domain_examples(d: str) -> str:
    from dgtf_engine.sa import learning_agenda as la
    label = (la.DOMAINS.get(d) or {}).get("label") or d
    return label


def answer(text: str) -> dict:
    t = str(text or "")
    if not re.search(r"(学过什么|学习进度|学完|学过|会什么|会用|会用什么|会不会|能不能用|怎么用|掌握|知识范围|你知道什么|能用来|长期记忆|记忆摘要|记得什么|你记得)",
                     t):
        return {"handled": False}
    # ★ [SA V0.16.24] “会不会打开浏览器/能不能操作窗口”是能力问题，不是
    #   学习事实召回；原实现被“会不会”截走，答成“已积累 N 条学习事实”。
    if (re.search(r"(浏览器|窗口|桌面|文件|Excel|Word|Office|电脑|本机)", t)
            and re.search(r"(会不会|能不能|可不可以|会用|能|可以)", t)
            and not re.search(r"(学过|学习|知识|技能|记忆|记得|掌握|课程|模块|"
                              r"原理|硬件|配置|代码|源码|怎么用)", t)):
        return {"handled": False}
    s = snapshot()
    if re.search(r"(长期记忆|记忆摘要|记得什么|你记得)", t):
        try:
            mem = _load(ROOT / "dgtf_memory" / "self" / "memory_summary.json")
        except Exception:
            mem = {}
        if mem:
            return {"handled": True, "kind": "learning_recall",
                    "answer": ("我的长期记忆摘要里有 %s 条事实、%s 个知识域、"
                               "%s 个 active 技能；最近自测 %s/%s。"
                               % (mem.get("facts"), len(mem.get("domains") or {}),
                                  len([x for x in (mem.get("skills") or [])
                                       if x.get("status") == "active"]),
                                  ((mem.get("last_quiz") or {}).get("score") or "?"),
                                  ((mem.get("last_quiz") or {}).get("total") or "?"))),
                    "evidence": [str(ROOT / "dgtf_memory" / "self" / "memory_summary.json")]}
    # specific applicability
    if re.search(r"(本机|电脑|硬件|配置)", t):
        ans = ("我学过本机硬件/系统档案，能用来回答配置、磁盘、显卡、系统版本、软件清单，"
               "也能据此做只读判断；证据是本机档案和学习事实。")
        ev = ["dgtf_memory/self/host_profile.json"]
    elif re.search(r"(底层代码|源码|代码|模块|架构|原理)", t):
        try:
            from dgtf_engine.sa import code_learning
            n_files = int(code_learning.load().get("file_count") or 358)
        except Exception:
            n_files = 358
        ans = ("我学过项目源码与底层原理：%d 个 Python 文件、%d 个核心模块深读；"
               "能回答模块职责、调用链、状态/IO、安全不变量和失败/回滚路径。"
               % (n_files, len(s.get("deep_modules") or [])))
        ev = [s["reports"]["code"], s["reports"]["deep"]]
    elif re.search(r"(技能|会不会做|能不能做|怎么用)", t):
        ans = ("我已掌握 active 技能：" + "、".join(
            x.get("name", "") for x in s.get("skills") or [] if x.get("status") == "active")
               + "。使用时仍需重新验证，不盲信记忆。")
        ev = ["dgtf_memory/self/skills.jsonl"]
    else:
        dom = "、".join(_domain_examples(d) for d in sorted(s.get("domains") or {}))
        stage = (s.get("stage") or {}).get("label") or "?"
        ans = ("我已经积累了 %d 条学习事实，当前阶段「%s」。覆盖：%s。"
               "已深读 %d 个核心模块。"
               % (s.get("facts"), stage, dom, len(s.get("deep_modules") or [])))
        ev = ["dgtf_memory/self/learning_facts.json"]
    return {"handled": True, "kind": "learning_recall", "answer": ans,
            "evidence": ev}


__all__ = ["snapshot", "answer", "facts"]
