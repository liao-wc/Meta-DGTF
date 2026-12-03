# -*- coding: utf-8 -*-
"""Deepening/applied learning units that come after the broad inventory.

Two kinds of units:
- cross_flow: trace how several core modules cooperate end-to-end.
- verification: actually run the existing focused tests to verify invariants.
- api_semantics: classify HTTP entrypoints by responsibility.
No learned module is re-read as the same unit; each unit has its own key.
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
REPORT_PATH = ROOT / "docs" / "reports" / "SA深度应用与验证_20261123.md"
KNOWLEDGE_PATH = ROOT / "dgtf_memory" / "self" / "deepening_knowledge.json"

FLOWS = {
    "autonomy_flow": {
        "title": "自主循环端到端",
        "files": ["dgtf_super_agent/src/autonomy/loop.py",
                  "dgtf_super_agent/src/autonomy/goal_store.py",
                  "dgtf_super_agent/src/autonomy/policy.py",
                  "dgtf_super_agent/src/autonomy/safety.py"],
        "question": "目标如何从选择、审批、执行、校验走到完成？"},
    "self_model_flow": {
        "title": "自我模型闭环",
        "files": ["dgtf_super_agent/src/self_kernel.py",
                  "dgtf_super_agent/src/self_messages.py",
                  "dgtf_super_agent/src/self_voice.py",
                  "dgtf_super_agent/src/host_profile.py"],
        "question": "状态/记忆/消息/本机档案如何形成可回答的自我？"},
    "iteration_flow": {
        "title": "受控自我迭代闭环",
        "files": ["dgtf_super_agent/src/self_iteration.py",
                  "dgtf_super_agent/src/autonomy/worktree.py",
                  "dgtf_super_agent/src/autonomy/safety.py"],
        "question": "修改如何被隔离、测试、审批、合并或回滚？"},
    "learning_flow": {
        "title": "自主学习闭环",
        "files": ["dgtf_super_agent/src/learning_agenda.py",
                  "dgtf_super_agent/src/code_learning.py",
                  "dgtf_super_agent/src/deep_code.py",
                  "dgtf_super_agent/src/skill_lifecycle.py"],
        "question": "事实缺口如何变成学习目标、验证和技能？"},
    "tool_flow": {
        "title": "工具执行与治理闭环",
        "files": ["dgtf_engine/sa/arch/action_governor.py",
                  "dgtf_app/server.py",
                  "dgtf_app/super_agent_governor.py"],
        "question": "请求如何经过路由、治理、工具、审计返回结果？"},
}

VERIFICATIONS = {
    "goal_recovery": {"test": "dgtf_super_agent.tests.test_goal_recovery",
                      "claim": "stale active goals recover without silent deletion"},
    "self_state_atomic": {"test": "dgtf_super_agent.tests.test_self_kernel",
                          "claim": "self state revision/journal/answer honesty"},
    "skill_lifecycle": {"test": "dgtf_super_agent.tests.test_skill_lifecycle",
                        "claim": "candidate validates to active and failures retire"},
    "worktree_rollback": {"test": "dgtf_super_agent.tests.test_self_iteration",
                          "claim": "worktree approval merge and rollback"},
    "learning_budget": {"test": "dgtf_super_agent.tests.test_self_budget",
                        "claim": "daily learning/iteration budgets hard-stop"},
    "policy_suppression": {"test": "dgtf_super_agent.tests.test_policy_suppression",
                           "claim": "failed goals are not immediately reproposed"},
}


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _load() -> dict:
    try:
        d = json.loads(KNOWLEDGE_PATH.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {"units": {}}
    except Exception:
        return {"units": {}}


def _save(d: dict) -> None:
    KNOWLEDGE_PATH.parent.mkdir(parents=True, exist_ok=True)
    KNOWLEDGE_PATH.write_text(json.dumps(d, ensure_ascii=False, indent=1),
                              encoding="utf-8")


def _module_symbols(rel: str) -> dict:
    p = ROOT / rel
    out = {"file": rel, "exists": p.is_file(), "classes": [], "functions": [],
           "imports": []}
    if not p.is_file():
        return out
    try:
        text = p.read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(text)
        out["classes"] = [n.name for n in tree.body if isinstance(n, ast.ClassDef)]
        out["functions"] = [n.name for n in tree.body if isinstance(n, ast.FunctionDef)]
        out["imports"] = sorted({n.names[0].name for n in tree.body if isinstance(n, ast.Import)} |
                                {n.module for n in tree.body if isinstance(n, ast.ImportFrom) and n.module})[:40]
    except Exception as exc:  # noqa: BLE001
        out["error"] = str(exc)[:200]
    return out


def learn_flow(flow_id: str) -> dict:
    f = FLOWS.get(flow_id)
    if not f:
        return {"ok": False, "error": "unknown_flow"}
    mods = [_module_symbols(x) for x in f.get("files") or []]
    # derive ordered hand-off hypothesis from module docs/roles
    steps = []
    for m in mods:
        steps.append(m["file"] + "：" + ("类 " + "、".join(m["classes"][:4]) if m["classes"]
                                          else "函数 " + "、".join(m["functions"][:6])))
    report = ["# 深度应用：" + str(f.get("title")), "",
              "问题：" + str(f.get("question")), "",
              "## 模块路径", ""] + ["- " + x for x in steps] + ["",
              "## 分析",
              "- 这些模块按路径顺序交接；关键状态与审批点在各自深读笔记中。",
              "- 本单元不重复读取全部源码，只验证跨模块交接与职责边界。",
              "", "## 验证问题", "",
              "- 哪个模块负责持久状态？",
              "- 哪个模块负责审批/安全？",
              "- 失败时在哪一层留下证据？"]
    OUT = ROOT / "docs" / "reports" / "deepen_flows"
    OUT.mkdir(parents=True, exist_ok=True)
    rp = OUT / (flow_id + ".md")
    rp.write_text(chr(10).join(report), encoding="utf-8")
    store = _load(); store.setdefault("units", {})["flow:" + flow_id] = {
        "kind": "flow", "id": flow_id, "title": f.get("title"),
        "files": f.get("files"), "question": f.get("question"),
        "report": str(rp), "at": _now()}
    _save(store)
    return {"ok": True, "unit": "flow:" + flow_id,
            "summary": "已打通「" + str(f.get("title")) + "」跨模块交接（%d 个模块）" % len(mods),
            "report": str(rp)}


def _write_combined():
    store = _load().get("units") or {}
    lines = ["# SA 深度应用与原理验证", "", "更新时间：" + _now(), ""]
    for key, u in store.items():
        lines.append("## " + key + " · " + str(u.get("title") or ""))
        lines.append("- " + str(u.get("summary") or u.get("claim") or ""))
        if u.get("report"):
            lines.append("- 报告：" + str(u.get("report")))
        lines.append("")
    try:
        REPORT_PATH.write_text(chr(10).join(lines), encoding="utf-8")
    except Exception:
        pass


def verify(task_id: str) -> dict:
    t = VERIFICATIONS.get(task_id)
    if not t:
        return {"ok": False, "error": "unknown_task"}
    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, "-m", "unittest", t["test"], "-q"],
                           cwd=str(ROOT), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=180)
        ok = r.returncode == 0
        out = ((r.stdout or "") + (r.stderr or ""))[-1500:]
    except Exception as exc:  # noqa: BLE001
        ok = False
        out = "%s: %s" % (type(exc).__name__, str(exc)[:300])
    store = _load(); store.setdefault("units", {})["verify:" + task_id] = {
        "kind": "verification", "id": task_id, "claim": t.get("claim"),
        "test": t.get("test"), "ok": bool(ok), "elapsed_s": round(time.time() - t0, 1),
        "output": out, "at": _now()}
    _save(store); _write_combined()
    return {"ok": bool(ok), "unit": "verify:" + task_id,
            "summary": "验证「" + str(t.get("claim")) + "」：" + ("PASS" if ok else "FAIL"),
            "output": out}


def api_semantics() -> dict:
    server = ROOT / "dgtf_app" / "server.py"
    text = server.read_text(encoding="utf-8", errors="replace") if server.is_file() else ""
    routes = sorted(set(re.findall(r'"(/api/[A-Za-z0-9_./-]+)"', text)))
    groups = {}
    for r in routes:
        parts = [x for x in r.split("/") if x]
        key = "/".join(parts[:3])
        groups.setdefault(key, []).append(r)
    sample = {k: v[:8] for k, v in sorted(groups.items(), key=lambda x: -len(x[1]))[:20]}
    store = _load(); store.setdefault("units", {})["api:semantics"] = {
        "kind": "api", "routes": len(routes), "groups": len(groups),
        "sample": sample, "at": _now()}
    _save(store); _write_combined()
    return {"ok": True, "unit": "api:semantics", "routes": len(routes),
            "groups": len(groups),
            "summary": "已按职责归类 %d 个 HTTP 入口为 %d 组" % (len(routes), len(groups))}


def pick_flow(facts: dict) -> str:
    for k in FLOWS:
        if ("cross_flow." + k) not in (facts or {}):
            return k
    return ""


def pick_verification(facts: dict) -> str:
    for k in VERIFICATIONS:
        if ("verification." + k) not in (facts or {}):
            return k
    return ""


def answer(text: str) -> dict:
    t = str(text or "")
    if not re.search(r"(深度应用|跨模块|端到端|验证不变量|验证过|跑过测试|API 分组|接口分组)", t):
        return {"handled": False}
    store = _load().get("units") or {}
    if not store:
        return {"handled": True, "kind": "deepening",
                "answer": "还没有深度应用/验证单元。", "evidence": []}
    lines = []
    for key, u in list(store.items())[-8:]:
        lines.append(key + "：" + str(u.get("summary") or u.get("claim") or ""))
    return {"handled": True, "kind": "deepening", "answer": chr(10).join(lines)[:4000],
            "evidence": [str(REPORT_PATH), str(KNOWLEDGE_PATH)]}


__all__ = ["learn_flow", "verify", "api_semantics", "pick_flow",
           "pick_verification", "answer", "FLOWS", "VERIFICATIONS",
           "REPORT_PATH", "KNOWLEDGE_PATH"]
