# -*- coding: utf-8 -*-
"""Deep, module-by-module semantic study of core project code.

Each study produces a principle note: responsibility, key symbols, internal
calls, state/IO side effects, guard points, invariants and verification
questions. It is read-only (AST + compile), never executes project code.
"""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "docs" / "reports" / "deep_code"
REPORT_PATH = ROOT / "docs" / "reports" / "SA底层原理深读_20261123.md"
KNOWLEDGE_PATH = ROOT / "dgtf_memory" / "self" / "code_deep_knowledge.json"

MODULES = {
    "loop": "dgtf_super_agent/src/autonomy/loop.py",
    "goal_store": "dgtf_super_agent/src/autonomy/goal_store.py",
    "safety": "dgtf_super_agent/src/autonomy/safety.py",
    "worktree": "dgtf_super_agent/src/autonomy/worktree.py",
    "policy": "dgtf_super_agent/src/autonomy/policy.py",
    "action_governor": "dgtf_super_agent/src/dgtf_arch/action_governor.py",
    "self_kernel": "dgtf_super_agent/src/self_kernel.py",
    "self_iteration": "dgtf_super_agent/src/self_iteration.py",
    "learning_agenda": "dgtf_super_agent/src/learning_agenda.py",
    "host_profile": "dgtf_super_agent/src/host_profile.py",
    "server": "dgtf_app/server.py",
    "governor": "dgtf_app/super_agent_governor.py",
}
ROLES = {
    "loop": "自主循环调度器：传感器→策略→安全门/人类门→执行→校验→评审→写入记忆",
    "goal_store": "目标账本：持久目标、状态迁移、owner/heartbeat/lease、stale 恢复与证据",
    "safety": "安全/审批层：不可逆动作分类、ApprovalStore 幂等审批、SafetyGate 裁决",
    "worktree": "隔离工作区：git worktree 创建/清理/合并；主工作区脏时拒绝合并",
    "policy": "目标策略：显式来源、积压/传感器异常提议、失败冷却、任务构建",
    "action_governor": "执行体：工具注册、计划/风险分类、审批/审计、shell/文件/桌面/HTTP 执行",
    "self_kernel": "自我模型：state/journal、能力/限制/目标/技能/健康快照、确定性自指问答",
    "self_iteration": "受控自我修改：worktree→测试→审批→合并/回滚；保护敏感路径",
    "learning_agenda": "自主学习：事实/TTL/缺口评分/阶段门控/只读探针/聊天反馈",
    "host_profile": "本机档案：只读采集 OS/硬件/软件/开发环境/目录/DGTF 路径，不采集凭据",
    "server": "本地 App/HTTP 入口：API 路由、守卫、服务启动、面板与自治线程接线",
    "governor": "Super Agent 治理提示：路由、预算、记忆/技能召回与系统提示构建",
}
INVARIANTS = {
    "loop": ["安全门在 store.start 之前裁决", "审批只消费一次", "校验失败不落 done", "人类问题挂起后下一 tick 可恢复"],
    "goal_store": ["状态迁移原子写", "owner_pid/heartbeat 用于 stale 判定", "失败保留 last_error/证据，不静默删除"],
    "safety": ["同 goal+签名 pending/approved 幂等", "rejected 绝不调用 runner", "批准后 consume 防重复执行"],
    "worktree": ["主工作区 dirty 时拒绝 merge", "合并失败 abort", "临时分支/worktree 必须清理"],
    "policy": ["目标来源显式记录", "6 小时内同名失败抑制", "不隐藏策略新增目标"],
    "action_governor": ["执行前 plan/approval/audit", "工具参数安全裁剪", "破坏性动作需审批"],
    "self_kernel": ["state/journal 原子写", "能力按真实探测报告", "自指问答不编造，未知明确说未知"],
    "self_iteration": ["主分支只经人工批准合并", "敏感文件禁止自动改", "回滚使用 git revert -m 1"],
    "learning_agenda": ["自主学习限定只读探针", "用户范围/阶段为硬边界", "事实必须带证据/时间/置信度"],
    "host_profile": ["只读采集", "不采集凭据", "事实/摘要与证据分离"],
    "server": ["写接口过 _guard", "静态资源/API 版本一致", "长任务异步/超时保护"],
    "governor": ["记忆/技能仅作提示需重验", "token/调用预算约束", "危险操作提示审批"],
}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _load() -> dict:
    try:
        d = json.loads(KNOWLEDGE_PATH.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"modules": {}}
    except Exception:
        return {"modules": {}}


def _save(d: dict) -> None:
    KNOWLEDGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    KNOWLEDGE_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=1),
                              encoding="utf-8")


def _call_names(node) -> list:
    out = []
    for n in ast.walk(node):
        if isinstance(n, ast.Call):
            f = n.func
            if isinstance(f, ast.Name):
                out.append(f.id)
            elif isinstance(f, ast.Attribute):
                out.append(f.attr)
    return out


def analyze(module_id: str) -> dict:
    rel = MODULES.get(module_id)
    if not rel:
        return {"ok": False, "error": "unknown_module"}
    p = ROOT / rel
    text = p.read_text(encoding="utf-8", errors="replace")
    tree = ast.parse(text)
    classes = []
    funcs = []
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            methods = []
            for m in node.body:
                if isinstance(m, ast.FunctionDef):
                    methods.append({"name": m.name, "calls": _call_names(m)[:30]})
            classes.append({"name": node.name, "doc": (ast.get_docstring(node) or "")[:500],
                            "methods": methods[:30]})
        elif isinstance(node, ast.FunctionDef):
            funcs.append({"name": node.name, "doc": (ast.get_docstring(node) or "")[:300],
                          "args": [a.arg for a in node.args.args][:12],
                          "calls": _call_names(node)[:30],
                          "lines": getattr(node, "end_lineno", 0) - getattr(node, "lineno", 0) + 1})
    imports = sorted({n.names[0].name for n in tree.body if isinstance(n, ast.Import)} |
                     {n.module for n in tree.body if isinstance(n, ast.ImportFrom) and n.module})
    io_hits = sorted(set(__import__("re").findall(
        r"(write_text|open\(|json\.dump|json\.loads|subprocess|Popen|os\.replace|Path\(|sqlite3|requests\.|urllib\.|socket\.|winreg|psutil)",
        text)))
    guard_hits = sorted(set(__import__("re").findall(
        r"(approval|Approval|safety|Safety|verif|Verif|gate|Gate|budget|Budget|lease|heartbeat|stale|rollback|cancel|STOP|PAUSE)",
        text)))
    state_paths = sorted(set(re.findall(r"dgtf_memory[^\s]+", text)))[:40]
    all_calls = []
    for f in funcs:
        all_calls.extend(f.get("calls") or [])
    for c in classes:
        for m in c.get("methods") or []:
            all_calls.extend(m.get("calls") or [])
    call_graph = {}
    for name in [f["name"] for f in funcs] + [c["name"] for c in classes]:
        if name:
            call_graph[name] = sorted(set(all_calls))[:20]
    return {"ok": True, "module": module_id, "file": rel,
            "role": ROLES.get(module_id, ""), "lines": len(text.splitlines()),
            "classes": classes, "functions": funcs, "imports": imports[:60],
            "io_hits": io_hits, "guard_hits": guard_hits,
            "state_paths": state_paths, "call_graph": call_graph,
            "invariants": INVARIANTS.get(module_id, []),
            "compiled": _compile(p)}


def _compile(p: Path) -> bool:
    try:
        r = subprocess.run([sys.executable, "-m", "py_compile", str(p)],
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=30)
        return r.returncode == 0
    except Exception:
        return False


def _questions(k: dict) -> list:
    qs = []
    role = k.get("role") or ""
    if k.get("classes"):
        qs.append("这个模块的核心类/对象是什么？")
    if k.get("call_graph"):
        qs.append("主调用链如何从入口走到状态写入？")
    if k.get("state_paths"):
        qs.append("它读写哪些持久状态？")
    if k.get("guard_hits"):
        qs.append("哪些地方做审批/安全/恢复保护？")
    if k.get("invariants"):
        qs.append("哪些不变量必须一直成立？")
    qs.append("它失败时如何回滚或留下证据？")
    return qs


def _render(k: dict) -> str:
    lines = ["# 底层原理深读：" + k.get("module", ""), "",
             "- 文件：" + str(k.get("file")), "- 行数：" + str(k.get("lines")),
             "- 角色：" + str(k.get("role")), "",
             "## 关键符号", ""]
    for c in (k.get("classes") or [])[:20]:
        lines.append("- class " + c["name"] + "：" + (c.get("doc") or "").replace(chr(10), " ")[:160])
        for m in (c.get("methods") or [])[:10]:
            lines.append("  - " + m["name"] + "()")
    for f in (k.get("functions") or [])[:60]:
        lines.append("- def " + f["name"] + "(" + ", ".join(f.get("args") or []) + ")"
                     + ("：" + (f.get("doc") or "").replace(chr(10), " ")[:120] if f.get("doc") else ""))
    lines += ["", "## 调用关系", ""]
    for name, calls in list((k.get("call_graph") or {}).items())[:40]:
        lines.append("- " + name + " → " + ", ".join(calls[:10]))
    lines += ["", "## 状态与 IO", ""]
    lines += ["- " + x for x in (k.get("state_paths") or [])]
    lines += ["- 读写信号：" + "、".join((k.get("io_hits") or [])[:20])]
    lines += ["", "## 安全/恢复点", ""]
    lines += ["- " + x for x in (k.get("guard_hits") or [])[:30]]
    lines += ["", "## 不变量", ""] + ["- " + x for x in (k.get("invariants") or [])]
    lines += ["", "## 深读问题", ""] + ["- " + x for x in _questions(k)]
    lines += ["", "## 验证", "",
              "- py_compile：" + ("PASS" if k.get("compiled") else "FAIL"),
              "- 边界：只读 AST/静态分析；未执行项目业务代码。"]
    return chr(10).join(lines)


def learn(module_id: str) -> dict:
    k = analyze(module_id)
    if not k.get("ok"):
        return k
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    p = OUT_DIR / (str(module_id) + ".md")
    p.write_text(_render(k), encoding="utf-8")
    store = _load()
    store.setdefault("modules", {})[str(module_id)] = k
    store["updated_at"] = _now()
    _save(store)
    # combined report index
    try:
        parts = ["# SA 底层原理深读（本机 DGTF 工程）", "",
                 "更新时间：" + _now(), ""]
        for mid in MODULES:
            if mid in (store.get("modules") or {}):
                m = store["modules"][mid]
                parts.append("## " + mid + " · " + str(m.get("role") or ""))
                parts.append("- 文件：" + str(m.get("file")) + "，行数 " + str(m.get("lines")))
                parts.append("- 不变量：" + "；".join(m.get("invariants") or []))
                parts.append("- 深读文件：docs/reports/deep_code/" + mid + ".md")
                parts.append("")
        REPORT_PATH.write_text(chr(10).join(parts), encoding="utf-8")
    except Exception:
        pass
    try:
        from . import self_kernel
        self_kernel.append_journal({"type": "deep_code_learning", "module": module_id,
                                    "file": k.get("file"), "compiled": k.get("compiled"),
                                    "report": str(p)})
    except Exception:
        pass
    try:
        from . import skill_lifecycle
        prop = skill_lifecycle.propose(
            "DGTF 底层原理深读", "逐模块阅读源码，抽取符号/调用/状态/保护点/不变量并验证",
            ["读取模块", "AST 符号解析", "调用与状态分析", "生成原理笔记", "py_compile 验证"],
            ["python", "ast", "py_compile"], "module note exists and compiled",
            [str(p)])
        sid = (prop.get("skill") or {}).get("id")
        if sid:
            skill_lifecycle.validate(sid, bool(k.get("compiled")), str(p),
                                     note="deep module " + module_id)
    except Exception:
        pass
    return {"ok": True, "module": module_id,
            "summary": ("已深读 " + module_id + "：" + str(k.get("role"))
                        + "；" + str(k.get("lines")) + " 行，"
                        + str(len(k.get("classes") or [])) + " 类，"
                        + str(len(k.get("functions") or [])) + " 函数，"
                        + "py_compile " + ("PASS" if k.get("compiled") else "FAIL")
                        + "；笔记 " + str(p)),
            "report": str(p), "compiled": k.get("compiled"),
            "knowledge": k}


def pick_next(facts: dict) -> str:
    for mid in MODULES:
        if ("code_deep." + mid) not in (facts or {}):
            return mid
    return ""


KEYWORDS = {
    "loop": ["自主循环", "循环", "tick", "审批前", "安全门"],
    "goal_store": ["目标", "租约", "heartbeat", "stale", "状态迁移"],
    "safety": ["审批", "安全", "不可逆", "approval", "rejected"],
    "worktree": ["工作区", "worktree", "合并", "隔离", "回滚"],
    "policy": ["策略", "失败", "冷却", "目标来源"],
    "action_governor": ["执行体", "工具", "审计", "命令", "action_governor"],
    "self_kernel": ["自我模型", "自我状态", "journal", "能力", "自指"],
    "self_iteration": ["自我迭代", "自我修改", "敏感路径"],
    "learning_agenda": ["自主学习", "知识缺口", "事实", "阶段"],
    "host_profile": ["本机档案", "硬件", "软件盘点"],
    "server": ["入口", "API", "HTTP", "服务端"],
    "governor": ["治理", "提示", "Super Agent", "预算"],
}


def answer(text: str) -> dict:
    t = str(text or "")
    if not __import__("re").search(
            r"(底层原理|原理|机制|不变量|深读|调用链|状态机|保证|"
            r"autonomy|self_kernel|源码|代码结构|代码地图|核心模块)", t, re.I):
        return {"handled": False}
    store = _load().get("modules") or {}
    if not store:
        return {"handled": True, "kind": "deep_code",
                "answer": "还没有底层原理笔记；先逐模块深读。", "evidence": []}
    hits = []
    for mid, k in store.items():
        if mid.lower() in t.lower() or (k.get("file") or "").split("/")[-1] in t:
            hits.append((mid, k))
    if not hits:
        for mid, kws in KEYWORDS.items():
            if mid in store and any(w.lower() in t.lower() for w in kws):
                hits.append((mid, store[mid]))
                break
    if not hits:
        # 不把“为什么”这类普通问题硬套到第一个模块上。
        return {"handled": False}
    lines = []
    for mid, k in hits[:3]:
        lines.append(mid + "：" + str(k.get("role")))
        lines.append("不变量：" + "；".join(k.get("invariants") or []))
        lines.append("关键符号：" + "、".join([c["name"] for c in (k.get("classes") or [])[:8]]
                                          + [f["name"] for f in (k.get("functions") or [])[:8]]))
    return {"handled": True, "kind": "deep_code", "answer": chr(10).join(lines)[:4000],
            "evidence": [str(REPORT_PATH), str(KNOWLEDGE_PATH)]}


__all__ = ["analyze", "learn", "answer", "pick_next", "MODULES",
           "REPORT_PATH", "KNOWLEDGE_PATH"]
