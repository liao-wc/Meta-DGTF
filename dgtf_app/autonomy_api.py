# -*- coding: utf-8 -*-
"""HTTP control plane for the autonomous loop (used by dgtf_app/server.py)."""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_LOCK = threading.Lock()
_THREAD = None
_RUNNING = False
_LAST_ERROR = ""


def _store():
    from dgtf_super_agent.src.autonomy.goal_store import GoalStore
    return GoalStore(ROOT)


def _loop(**kw):
    from dgtf_super_agent.src.autonomy.loop import AutonomyLoop
    return AutonomyLoop(ROOT, **kw)


def status() -> dict:
    from dgtf_super_agent.src.autonomy.memory import MemoryStore
    from dgtf_super_agent.src.autonomy.sensors import collect as sensors
    loop = _loop()
    st = loop.status()
    snap = loop.store.stats()
    try:
        sen = sensors(ROOT, check_app=True)
    except Exception as exc:  # noqa: BLE001
        sen = {"error": str(exc)[:300], "anomalies": []}
    try:
        from dgtf_super_agent.src.dgtf_arch.orchestration_stats import snapshot as _ost
        _stats = _ost(ROOT)
    except Exception:
        _stats = {}
    try:
        from dgtf_app.autonomy_human_api import human_pending as _hp
        from dgtf_app.autonomy_human_api import approvals_pending as _ap
        _hp_n = _hp().get("count", 0)
        _ap_n = _ap().get("count", 0)
    except Exception:
        _hp_n, _ap_n = 0, 0
    return {"ok": True, "state": st.get("state") or "new",
            "running": bool(_RUNNING), "last_error": _LAST_ERROR,
            "orchestration_stats": _stats,
            "human_pending": _hp_n, "approvals_pending": _ap_n,
            "goals": snap,
            "memory": MemoryStore(ROOT).stats(),
            "sensors": {"anomalies": sen.get("anomalies") or [],
                        "git": sen.get("git") or {},
                        "app": sen.get("app") or {},
                        "architecture": sen.get("architecture") or {},
                        "dsh": sen.get("dsh") or {},
                        "dsh_guard": sen.get("dsh_guard") or {},
                        "guard": json.loads((ROOT / "dgtf_memory"
                                             / "autonomy" / "guard.json")
                                            .read_text(encoding="utf-8")
                                            if (ROOT / "dgtf_memory"
                                                / "autonomy" / "guard.json").is_file()
                                            else "{}")},
            "last": st, "ts": time.strftime("%Y-%m-%dT%H:%M:%S")}


# 目标列表字段白名单：result 字段（历史执行结果）曾占 1.4MB 的 80%，
# 而 UI 只渲染 id/title/status；slim=1 用于列表，全量默认保留给排障/自动化。
_GOAL_SLIM_KEYS = ("id", "title", "status", "priority", "source", "parent",
                   "attempts", "max_attempts", "created_at", "updated_at",
                   "started_at", "finished_at", "last_error")


def goals(slim: bool = False) -> dict:
    st = _store()
    rows = st.goals()
    if slim:
        rows = [{k: g.get(k) for k in _GOAL_SLIM_KEYS} for g in rows]
    return {"ok": True, "stats": st.stats(), "goals": rows}


def sensors() -> dict:
    from dgtf_super_agent.src.autonomy.sensors import collect
    return {"ok": True, "sensors": collect(ROOT, check_app=False)}


def _run_loop(steps: int = 100000, interval: float = 30.0,
              tests: str = "", review: bool = False,
              self_modify: bool = False) -> None:
    global _RUNNING
    try:
        loop = _loop(interval=interval, tests=tests,
                     review_required=review,
                     allow_self_modify=self_modify,
                     app_repair=False)
        loop.run(steps=max(1, int(steps)))
    except Exception as exc:  # noqa: BLE001
        _log_bg_error("run_loop", exc)
        global _LAST_ERROR
        _LAST_ERROR = "%s: %s" % (type(exc).__name__, str(exc)[:300])
        try:
            (ROOT / "dgtf_memory" / "autonomy" / "last_error.txt").write_text(
                _LAST_ERROR, encoding="utf-8")
        except Exception:
            pass
    finally:
        with _LOCK:
            _RUNNING = False


def post(action: str, data: dict = None) -> dict:
    global _THREAD, _RUNNING
    d = dict(data or {})
    a = str(action or "").strip().lower()
    auto = ROOT / "dgtf_memory" / "autonomy"
    auto.mkdir(parents=True, exist_ok=True)
    if a in ("stop", "pause"):
        (auto / ("STOP" if a == "stop" else "PAUSE")).write_text(a, encoding="utf-8")
        if a == "stop":
            with _LOCK:
                _RUNNING = False
        return {"ok": True, "action": a, "state": a}
    if a == "resume":
        for name in ("STOP", "PAUSE"):
            try:
                (auto / name).unlink()
            except Exception:
                pass
        return {"ok": True, "action": a, "state": "resumed"}
    if a == "add_goal":
        title = str(d.get("title") or "").strip()
        if not title:
            return {"ok": False, "error": "title_required"}
        g = _store().add(title, str(d.get("objective") or title),
                         priority=int(d.get("priority") or 5),
                         success_criteria=list(d.get("success_criteria") or []),
                         source="app")
        return {"ok": True, "goal": g}
    if a == "seed":
        from dgtf_super_agent.src.autonomy.goal_store import seed_phases
        rows = seed_phases(_store())
        return {"ok": True, "seeded": [x["title"] for x in rows]}
    if a == "run_once":
        with _LOCK:
            _THREAD = threading.Thread(
                target=_run_once_bg,
                kwargs={"tests": str(d.get("tests") or ""),
                        "review": bool(d.get("review")),
                        "self_modify": bool(d.get("self_modify"))},
                daemon=True)
            _THREAD.start()
        return {"ok": True, "action": a, "started": True}
    if a == "start":
        with _LOCK:
            if _RUNNING:
                return {"ok": True, "action": a, "already_running": True}
            _RUNNING = True
            _THREAD = threading.Thread(
                target=_run_loop,
                kwargs={"steps": int(d.get("steps") or 100000),
                        "interval": float(d.get("interval") or 30.0),
                        "tests": str(d.get("tests") or ""),
                        "review": bool(d.get("review")),
                        "self_modify": bool(d.get("self_modify"))},
                daemon=True)
            _THREAD.start()
        return {"ok": True, "action": a, "started": True}
    return {"ok": False, "error": "unknown_action:" + a}


def _log_bg_error(kind: str, exc: BaseException) -> None:
    """后台线程异常落盘，避免 tick 失败被静默吞掉。"""
    try:
        import time as _t
        import traceback
        p = ROOT / "dgtf_memory" / "autonomy" / "bg_errors.log"
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write("[%s] %s: %s\n" % (
                _t.strftime("%Y-%m-%dT%H:%M:%S"), kind,
                "".join(traceback.format_exception(type(exc), exc,
                                                   exc.__traceback__))))
    except Exception:  # noqa: BLE001
        pass


def _run_once_bg(tests: str = "", review: bool = False,
                 self_modify: bool = False) -> None:
    from dgtf_super_agent.src.autonomy.loop import AutonomyLoop
    try:
        AutonomyLoop(ROOT, tests=tests, review_required=review,
                     allow_self_modify=self_modify).tick()
    except Exception as exc:  # noqa: BLE001
        _log_bg_error("run_once", exc)


def handle(p: str, q: dict, method: str = "GET", data: dict = None) -> dict:
    if p == "/api/autonomy/status":
        return status()
    if p == "/api/autonomy/goals":
        _slim = str((q.get("slim") or [""])[0]).strip().lower() in (
            "1", "true", "yes")
        return goals(slim=_slim)
    if p == "/api/autonomy/sensors":
        return sensors()
    if p == "/api/autonomy/memory/search":
        try:
            from dgtf_super_agent.src.autonomy.memory import MemoryStore
            _q = q.get("q") or q.get("query") or [""]
            if isinstance(_q, list):
                _q = _q[0] if _q else ""
            _n = q.get("n") or q.get("limit") or [10]
            if isinstance(_n, list):
                _n = _n[0] if _n else 10
            rows = MemoryStore(ROOT).search(str(_q or ""), int(_n or 10))
            return {"ok": True, "query": str(_q or ""),
                    "rows": rows, "n": len(rows)}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200])}
    try:
        from dgtf_app.autonomy_human_api import (
            human_pending, approvals_pending, external_tail,
            answer_question, reject_question, decide_approval)
    except Exception:
        human_pending = approvals_pending = external_tail = None
        answer_question = reject_question = decide_approval = None
    if p == "/api/autonomy/human":
        return (human_pending() if human_pending else {}
                or {"ok": False, "error": "human_api_unavailable"})
    if p == "/api/autonomy/approvals":
        return (approvals_pending() if approvals_pending else {}
                or {"ok": False, "error": "approval_api_unavailable"})
    if p == "/api/autonomy/outbox":
        return (external_tail() if external_tail else {}
                or {"ok": False, "error": "outbox_api_unavailable"})
    if method == "POST":
        _a = str((data or {}).get("action") or "").lower()
        if _a == "answer_question" and answer_question:
            return answer_question(data)
        if _a == "reject_question" and reject_question:
            return reject_question(data)
        if _a == "decide_approval" and decide_approval:
            return decide_approval(data)
        return post(_a, data)
    return {"ok": False, "error": "unknown_endpoint"}


def autostart(interval: float = 30.0, review: bool = True,
              self_modify: bool = True, steps: int = 100000) -> dict:
    """Start the autonomous loop at app startup. UI is monitoring only."""
    global _RUNNING
    auto = ROOT / "dgtf_memory" / "autonomy"
    auto.mkdir(parents=True, exist_ok=True)
    if (auto / "STOP").exists():
        return {"ok": True, "started": False, "reason": "stopped_by_marker"}
    with _LOCK:
        if _RUNNING:
            return {"ok": True, "started": False, "reason": "already_running"}
        _RUNNING = True
        t = threading.Thread(target=_run_loop,
                             kwargs={"steps": int(steps),
                                     "interval": float(interval),
                                     "tests": "",
                                     "review": bool(review),
                                     "self_modify": bool(self_modify)},
                             daemon=True, name="autonomy-loop")
        t.start()
        return {"ok": True, "started": True, "interval": float(interval),
                "review": bool(review), "self_modify": bool(self_modify)}


def ensure_autostart(interval: float = 30.0, review: bool = True,
                     self_modify: bool = True, steps: int = 100000) -> dict:
    """Start + keep the autonomy loop alive without any UI interaction."""
    first = autostart(interval=interval, review=review,
                      self_modify=self_modify, steps=steps)

    def _watch():
        import time as _t
        while True:
            _t.sleep(60.0)
            try:
                if (ROOT / "dgtf_memory" / "autonomy" / "STOP").exists():
                    continue
                with _LOCK:
                    alive = _RUNNING
                if not alive:
                    autostart(interval=interval, review=review,
                              self_modify=self_modify, steps=steps)
            except Exception as exc:  # noqa: BLE001
                _log_bg_error("watchdog", exc)

    threading.Thread(target=_watch, daemon=True,
                     name="autonomy-watchdog").start()
    return {"ok": True, "first": first, "watchdog": True,
            "interval": float(interval)}
