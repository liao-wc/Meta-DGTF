# -*- coding: utf-8 -*-
"""DSH goal-round 语义的 SA 纯状态适配层。

DSH 的 goal 是会话级持久状态：phase（active/paused/blocked/complete）、
单调 revision、已准入 Round 数、Round 上限、blocker 代码；自动续行权限
（armed/disarmed）是进程本地状态，会话边界后必须 disarm，直到显式 resume。

这里不依赖会话日志，也不执行任务，只提供可单测的纯函数；SA 的
autonomy_driver 负责把结果落盘与驱动。
"""
from __future__ import annotations

import copy
import time

PHASES = ("active", "paused", "blocked", "complete")
ACTIVE = "active"
PAUSED = "paused"
BLOCKED = "blocked"
COMPLETE = "complete"

DEFAULT_MAX_ROUNDS = 256


def _now(now=None) -> float:
    return float(now if now is not None else time.time())


def _clone(s: dict) -> dict:
    return copy.deepcopy(s or {})


def new(goal: str, max_rounds: int = DEFAULT_MAX_ROUNDS,
        now=None, revision: int = 1) -> dict:
    max_rounds = max(1, min(10000, int(max_rounds or DEFAULT_MAX_ROUNDS)))
    return {
        "goal": str(goal or ""),
        "phase": ACTIVE,
        "revision": int(revision),
        "rounds_started": 0,
        "max_goal_rounds": max_rounds,
        "activation": "armed",
        "blocker": {},
        "created_at": _now(now),
        "updated_at": _now(now),
    }


def _check_phase(s: dict):
    if str((s or {}).get("phase") or "") not in PHASES:
        raise ValueError("invalid goal phase")


def update(state: dict, action: str, payload=None, now=None,
           expected_revision=None) -> dict:
    """CAS 风格变更；不合法时抛 ValueError。"""
    s = _clone(state)
    _check_phase(s)
    if expected_revision is not None and int(s.get("revision") or 0) != int(expected_revision):
        raise ValueError("stale goal revision")
    action = str(action or "")
    p = dict(payload or {})
    if action == "edit":
        if "goal" in p:
            s["goal"] = str(p.get("goal") or "")
        if "max_goal_rounds" in p:
            s["max_goal_rounds"] = max(1, min(10000, int(p["max_goal_rounds"])))
    elif action == "pause":
        if s["phase"] in (COMPLETE,):
            raise ValueError("cannot pause complete goal")
        s["phase"] = PAUSED
        s["activation"] = "disarmed"
    elif action == "resume":
        if s["phase"] == COMPLETE:
            raise ValueError("cannot resume complete goal")
        if int(s.get("rounds_started") or 0) >= int(s.get("max_goal_rounds") or 0):
            raise ValueError("round limit reached")
        s["phase"] = ACTIVE
        s["activation"] = "armed"
        s["blocker"] = {}
    elif action == "complete":
        s["phase"] = COMPLETE
        s["activation"] = "disarmed"
    elif action == "block":
        s["phase"] = BLOCKED
        s["activation"] = "disarmed"
        s["blocker"] = {"code": str(p.get("code") or "blocked"),
                        "message": str(p.get("message") or "")[:2000]}
    elif action == "disarm":
        s["activation"] = "disarmed"
    elif action == "arm":
        if s["phase"] == ACTIVE and int(s.get("rounds_started") or 0) < int(s.get("max_goal_rounds") or 0):
            s["activation"] = "armed"
    elif action == "record_round":
        if s["phase"] != ACTIVE or s["activation"] != "armed":
            raise ValueError("goal is not armed")
        if int(s.get("rounds_started") or 0) >= int(s.get("max_goal_rounds") or 0):
            raise ValueError("round limit reached")
        s["rounds_started"] = int(s.get("rounds_started") or 0) + 1
        if s["rounds_started"] >= int(s["max_goal_rounds"]):
            s["phase"] = BLOCKED
            s["activation"] = "disarmed"
            s["blocker"] = {"code": "round-limit",
                            "message": "reached max goal rounds"}
    else:
        raise ValueError("unknown goal action: " + action)
    s["revision"] = int(s.get("revision") or 0) + 1
    s["updated_at"] = _now(now)
    return s


def on_session_boundary(state: dict, now=None) -> dict:
    """会话开始/恢复/fork 后：active 也必须 disarmed，等待显式 resume。"""
    s = _clone(state)
    if s.get("phase") == ACTIVE:
        s["activation"] = "disarmed"
        s["revision"] = int(s.get("revision") or 0) + 1
        s["updated_at"] = _now(now)
    return s


def can_continue(state: dict) -> bool:
    s = state or {}
    return (str(s.get("phase") or "") == ACTIVE
            and str(s.get("activation") or "") == "armed"
            and int(s.get("rounds_started") or 0) < int(s.get("max_goal_rounds") or 0))


def remaining(state: dict) -> int:
    return max(0, int((state or {}).get("max_goal_rounds") or 0)
               - int((state or {}).get("rounds_started") or 0))


def summary(state: dict) -> dict:
    s = state or {}
    return {
        "goal": str(s.get("goal") or ""),
        "phase": str(s.get("phase") or ""),
        "revision": int(s.get("revision") or 0),
        "rounds_started": int(s.get("rounds_started") or 0),
        "max_goal_rounds": int(s.get("max_goal_rounds") or 0),
        "remaining": remaining(s),
        "activation": str(s.get("activation") or "disarmed"),
        "blocker": dict(s.get("blocker") or {}),
    }
