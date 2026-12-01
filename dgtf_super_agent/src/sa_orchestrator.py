# -*- coding: utf-8 -*-
"""SA master orchestrator: remote-guided routing + plan, deterministic fallback.

The remote model is the decision layer when available: it returns a compact
JSON route (chat / local_tool / task), tool hints and a short plan. Rules stay
as the safety net (never let a planner turn a tool task into pure chat).
"""
from __future__ import annotations
import json
import re
import time
from pathlib import Path

from . import backend_dispatch as bd

_ROOT = Path(__file__).resolve().parents[2]
_LOG = _ROOT / "dgtf_memory" / "orchestrator_decisions.jsonl"

_LOCAL_RE = re.compile(
    r"(读取|查看|打开|看看|读一下).+\.(?:md|py|json|txt|yaml|yml|toml|log|js|ts|css|html)"
    r"|(列出|查看|看看).+(目录|文件夹)")


def can_local_task(text: str) -> bool:
    return bool(_LOCAL_RE.search(str(text or "")))


def _rule_route(text: str) -> str:
    t = str(text or "").strip()
    if can_local_task(t):
        return "local_tool"
    if not bd.needs_tools(t) and not bd.write_intent(t):
        return "chat"
    return "task"


def _parse_json(s: str):
    s = str(s or "")
    try:
        return json.loads(s)
    except Exception:
        pass
    a, b = s.find("{"), s.rfind("}")
    if a >= 0 and b > a:
        try:
            return json.loads(s[a:b + 1])
        except Exception:
            return None
    return None


def _remote_plan(text: str, history, timeout: float = 10.0) -> dict:
    # 实测中文 JSON 指令会让 deepseek-flash 长思考到 8-15s；
    # 英文单词分类稳定在 ~6s，且足够做总调度路由。
    prompt = (
        "Classify the user message into exactly one route:\n"
        "- chat: question/explanation/chitchat only\n"
        "- local_tool: read local file title/line/line-count/list directory\n"
        "- task: run commands, modify code, multi-step execution\n"
        "Reply with ONE word only: chat, local_tool, or task.\n"
        "Message: " + str(text)[:1200]
    )
    reg = bd.build_registry_cls() if False else None
    from .backend_impls import build_registry
    reg = build_registry({})
    ctx = {"budget_mode": "balanced", "skip_balance_probe": True,
           "backend_timeout_s": min(10.0, timeout), "history": []}
    planned = {"chain": ["remote"], "reasons": ["master router"],
               "unavailable": [], "chosen": "remote"}
    r = bd.dispatch(prompt, ctx, reg, planned=planned)
    if not r.get("ok"):
        return {"ok": False, "error": "planner_failed"}
    raw = str(r.get("answer") or "").strip()
    route = ""
    for cand in ("local_tool", "chat", "task"):
        if cand in raw.lower():
            route = cand
            break
    if not route:
        return {"ok": False, "error": "planner_bad_route",
                "raw": raw[:200]}
    tools = {"chat": ["remote"], "local_tool": ["local_fs"],
             "task": ["dsh_agent"]}[route]
    return {"ok": True, "route": route,
            "reason": "remote_one_word",
            "tools": tools, "plan": [],
            "elapsed_ms": r.get("attempts", [{}])[-1].get("ms") if r.get("attempts") else None}


def decide(text: str, history=None, allow_remote: bool = True) -> dict:
    t = str(text or "").strip()
    rule = _rule_route(t)
    out = {"ok": True, "route": rule, "rule_route": rule,
           "planner": "rule", "reason": "deterministic", "tools": [],
           "plan": [], "planner_ms": 0}
    t0 = time.time()
    # 只对 task 调用 remote 规划；chat 走规则直连，避免规划延迟压过回答。
    if allow_remote and rule == "task":
        p = _remote_plan(t, history)
        out["planner_ms"] = int((time.time() - t0) * 1000)
        if p.get("ok"):
            pr = p["route"]
            # 安全规则：规则判 task 时绝不允许降级成 chat。
            if rule == "task" and pr == "chat":
                pr = "task"
            if rule == "chat" and pr == "task":
                pr = "task"
            if pr == "local_tool" and not can_local_task(t):
                pr = rule
            out.update({"route": pr, "planner": "remote",
                        "reason": p.get("reason") or "remote_plan",
                        "tools": p.get("tools") or [],
                        "plan": p.get("plan") or []})
        else:
            out["planner_error"] = p.get("error") or "unknown"
    out["elapsed_ms"] = int((time.time() - t0) * 1000)
    _record(t, out)
    return out


def _record(text: str, dec: dict) -> None:
    try:
        _LOG.parent.mkdir(parents=True, exist_ok=True)
        row = {"ts": time.time(), "text": str(text)[:300],
               "route": dec.get("route"), "rule_route": dec.get("rule_route"),
               "planner": dec.get("planner"), "reason": dec.get("reason"),
               "tools": dec.get("tools") or [], "plan": dec.get("plan") or [],
               "planner_ms": dec.get("planner_ms")}
        with open(_LOG, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:  # noqa: BLE001
        pass


def status(limit: int = 20) -> dict:
    rows = []
    try:
        lines = _LOG.read_text(encoding="utf-8", errors="replace").splitlines()
        for line in lines[-max(1, int(limit)):]:
            try:
                rows.append(json.loads(line))
            except Exception:
                continue
    except Exception:
        pass
    return {"ok": True, "count": len(rows), "items": rows,
            "log": str(_LOG)}
