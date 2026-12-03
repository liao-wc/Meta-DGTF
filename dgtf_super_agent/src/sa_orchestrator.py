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

from dgtf_engine.sa import backend_dispatch as bd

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


def _remote_plan(text: str, history, timeout: float = 8.0) -> dict:
    """Fast remote router: one-word classification via direct API.

    Going through backend_dispatch added the chat system prompt + auto
    thinking selection, which made a one-word route take 8-15s. Direct client
    with max_tokens=8 and thinking disabled returns in ~0.5-0.8s (measured).
    """
    prompt = (
        "Classify the user message into exactly one route: "
        "chat (pure Q&A), local_tool (read local file title/line/list dir), "
        "task (run commands/modify code/multi-step). "
        "Reply with ONE word only. Message: " + str(text)[:800]
    )
    route = ""
    try:
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        llm = OpenAICompatibleClient(
            base_url="https://api.deepseek.com/v1",
            model="deepseek-flash",
            api_key_env="Super_Agent_API_KEY", timeout=8.0)
        resp = llm.chat([{"role": "user", "content": prompt}],
                        temperature=0, max_tokens=8,
                        thinking="disabled", reasoning_effort="low")
        raw = str(getattr(resp, "content", "") or "").strip()
        low = raw.lower()
        for cand in ("local_tool", "chat", "task"):
            if cand in low:
                route = cand
                break
        if not route:
            return {"ok": False, "error": "planner_bad_route", "raw": raw[:120]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "planner_failed",
                "raw": "%s: %s" % (type(exc).__name__, str(exc)[:120])}
    tools = {"chat": ["remote"], "local_tool": ["local_fs"],
             "task": ["dsh_agent"]}[route]
    return {"ok": True, "route": route, "reason": "remote_fast_one_word",
            "tools": tools, "plan": [], "elapsed_ms": None}


_ROUTE_CACHE = {}
_ROUTE_TTL = 300.0


def decide(text: str, history=None, allow_remote: bool = True) -> dict:
    t = str(text or "").strip()
    import hashlib as _h
    import time as _t
    _ck = _h.sha1((str(allow_remote) + "|" + t).encode("utf-8")).hexdigest()
    _now = _t.time()
    _rec = _ROUTE_CACHE.get(_ck) or {}
    if _rec and _now - float(_rec.get("t") or 0) < _ROUTE_TTL:
        out = dict(_rec.get("dec") or {})
        out["cached"] = True
        out["elapsed_ms"] = 0
        _record(t, out)
        return out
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
    out["cached"] = False
    try:
        _ROUTE_CACHE[_ck] = {"t": _now, "dec": dict(out)}
        if len(_ROUTE_CACHE) > 256:
            for _k in sorted(_ROUTE_CACHE, key=lambda x: _ROUTE_CACHE[x]["t"])[:128]:
                _ROUTE_CACHE.pop(_k, None)
    except Exception:
        pass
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