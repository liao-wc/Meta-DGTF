"""自主循环内核：纯状态机，没有 IO、不看系统时钟、不调 LLM。

一次「步」的输入是 (state, observation)，输出是一个 action：

    continue  —— 还能干，执行下一步
    wait      —— 环境不可用（DSH 没起/额度不足），退避等待
    pause     —— 需要人看一眼（连续无进展）
    done      —— 目标达成或步数预算用尽
    blocked   —— 硬阻塞（连续失败/环境长期不可用）

设计约束：
- 所有时间都由调用方以 `now` 传进来，内核不 import time；
- 所有输出都是新 dict（不改入参），方便持久化与回放；
- 判据可仿真：给定 observation 序列，状态轨迹必须唯一确定。
"""
from __future__ import annotations

import hashlib
import json

STATUS_IDLE = "idle"
STATUS_RUNNING = "running"
STATUS_WAITING = "waiting"
STATUS_PAUSED = "paused"
STATUS_DONE = "done"
STATUS_BLOCKED = "blocked"
TERMINAL = (STATUS_DONE, STATUS_BLOCKED)

ACTION_CONTINUE = "continue"
ACTION_WAIT = "wait"
ACTION_PAUSE = "pause"
ACTION_DONE = "done"
ACTION_BLOCKED = "blocked"

DEFAULTS = {
    "max_steps": 5,
    "max_failures": 2,
    "no_progress_limit": 2,
    "max_wait_s": 300,
    "wait_backoff_s": 30,
}


def mission_id(goal: str) -> str:
    h = hashlib.sha256(str(goal or "").encode("utf-8", "replace")).hexdigest()[:10]
    return "m-" + h


def new_state(goal: str, **over):
    cfg = dict(DEFAULTS)
    cfg.update({k: v for k, v in over.items() if k in DEFAULTS})
    return {
        "mission_id": mission_id(goal),
        "goal": str(goal or ""),
        "status": STATUS_IDLE,
        "step": 0,
        "failures": 0,
        "no_progress": 0,
        "wait_s": 0.0,
        "created_at": 0.0,
        "updated_at": 0.0,
        "stop_reason": "",
        "last_action": "",
        "budget": {k: cfg[k] for k in DEFAULTS},
        "history": [],
    }


def decide(state: dict, obs: dict) -> dict:
    """纯决策：给定状态与环境观察，返回 {action, reason}。"""
    status = str(state.get("status") or STATUS_IDLE)
    if status in TERMINAL:
        return {"action": ACTION_DONE if status == STATUS_DONE else ACTION_BLOCKED,
                "reason": str(state.get("stop_reason") or "terminal")}
    b = dict(DEFAULTS)
    b.update(state.get("budget") or {})
    step = int(state.get("step") or 0)
    fails = int(state.get("failures") or 0)
    noprog = int(state.get("no_progress") or 0)
    wait_s = float(state.get("wait_s") or 0.0)

    if obs.get("goal_done"):
        return {"action": ACTION_DONE, "reason": "goal_done"}
    if step >= int(b["max_steps"]):
        return {"action": ACTION_DONE, "reason": "budget_steps"}
    if fails >= int(b["max_failures"]):
        return {"action": ACTION_BLOCKED, "reason": "failures"}
    if noprog >= int(b["no_progress_limit"]):
        return {"action": ACTION_PAUSE, "reason": "no_progress"}
    if not obs.get("env_available", True):
        if wait_s >= float(b["max_wait_s"]):
            return {"action": ACTION_BLOCKED, "reason": "env_unavailable"}
        return {"action": ACTION_WAIT, "reason": "env_unavailable"}
    return {"action": ACTION_CONTINUE, "reason": ""}


def apply(state: dict, action: dict, result: dict = None, now: float = 0.0) -> dict:
    """把一次决策/执行结果落到新状态（入参不改）。"""
    s = json.loads(json.dumps(state, ensure_ascii=False))
    act = str((action or {}).get("action") or ACTION_CONTINUE)
    reason = str((action or {}).get("reason") or "")
    res = dict(result or {})
    s["updated_at"] = float(now or 0.0)
    s["last_action"] = act
    b = dict(DEFAULTS)
    b.update(s.get("budget") or {})

    if act == ACTION_CONTINUE:
        s["status"] = STATUS_RUNNING
        s["step"] = int(s.get("step") or 0) + 1
        ok = bool(res.get("ok"))
        if ok:
            s["failures"] = 0
        else:
            s["failures"] = int(s.get("failures") or 0) + 1
        if res.get("progress"):
            s["no_progress"] = 0
        else:
            s["no_progress"] = int(s.get("no_progress") or 0) + 1
        s["wait_s"] = 0.0
        # ★ 走到预算上限就地收口：不让"完成"依赖下一次 tick，
        #   否则驱动停摆时状态会永远停在 running（仿真里立刻暴露）。
        if int(s["step"]) >= int(b["max_steps"]):
            s["status"] = STATUS_DONE
            s["stop_reason"] = "budget_steps"
            if int(s.get("failures") or 0) > 0:
                # 步数是花完了，但最后是失败收场 —— 不许标成"完成"。
                s["status"] = STATUS_BLOCKED
                s["stop_reason"] = "budget_steps_failed"
    elif act == ACTION_WAIT:
        s["status"] = STATUS_WAITING
        s["wait_s"] = float(s.get("wait_s") or 0.0) + float(b["wait_backoff_s"])
    elif act == ACTION_PAUSE:
        s["status"] = STATUS_PAUSED
        s["stop_reason"] = reason
    elif act == ACTION_BLOCKED:
        s["status"] = STATUS_BLOCKED
        s["stop_reason"] = reason
    elif act == ACTION_DONE:
        s["status"] = STATUS_DONE
        s["stop_reason"] = reason

    s["history"].append({
        "step": s.get("step"),
        "action": act,
        "reason": reason,
        "ok": bool(res.get("ok")) if act == ACTION_CONTINUE else None,
        "progress": bool(res.get("progress")) if act == ACTION_CONTINUE else None,
        "note": str(res.get("note") or "")[:200],
        "at": float(now or 0.0),
    })
    if len(s["history"]) > 200:
        s["history"] = s["history"][-200:]
    return s


def resume(state: dict, now: float = 0.0) -> dict:
    """人工恢复：pause/waiting → running，并清掉对应计数。"""
    s = json.loads(json.dumps(state, ensure_ascii=False))
    if str(s.get("status") or "") in TERMINAL:
        return s
    s["status"] = STATUS_RUNNING
    s["no_progress"] = 0
    s["failures"] = 0
    s["wait_s"] = 0.0
    s["stop_reason"] = ""
    s["updated_at"] = float(now or 0.0)
    return s


def pause(state: dict, now: float = 0.0) -> dict:
    s = json.loads(json.dumps(state, ensure_ascii=False))
    if str(s.get("status") or "") in TERMINAL:
        return s
    s["status"] = STATUS_PAUSED
    s["stop_reason"] = "manual"
    s["updated_at"] = float(now or 0.0)
    return s


def summary(state: dict) -> dict:
    """给 App 展示用：只挑必要字段。"""
    s = state or {}
    hist = s.get("history") or []
    return {
        "mission_id": s.get("mission_id"),
        "goal": s.get("goal"),
        "status": s.get("status"),
        "step": s.get("step"),
        "budget_steps": (s.get("budget") or {}).get("max_steps"),
        "failures": s.get("failures"),
        "no_progress": s.get("no_progress"),
        "stop_reason": s.get("stop_reason"),
        "last_action": s.get("last_action"),
        "updated_at": s.get("updated_at"),
        "last_note": (hist[-1] or {}).get("note") if hist else "",
        "steps_done": len([h for h in hist if h.get("action") == ACTION_CONTINUE]),
        "plan_budget_s": (s.get("plan_budget_s")),
        "plan_ms": s.get("plan_ms"),
        "plan_backend": s.get("plan_backend"),
    }
