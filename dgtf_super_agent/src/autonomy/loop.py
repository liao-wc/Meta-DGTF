# -*- coding: utf-8 -*-
"""The autonomy loop: observe → choose goal → act → verify → learn → repeat.

P0 is the closed loop. P2 self-modification is isolated in a git worktree;
P3 adds budget and an independent review gate. No action is done without a
verifier result.
"""
from __future__ import annotations

import json
import os
import time
from pathlib import Path

from .goal_store import GoalStore
from .memory import MemoryStore
from .policy import Policy
from .review import Budget, Reviewer
from .sensors import collect as collect_sensors
from .verifier import Verifier


def _wants_self_modify(goal: dict) -> bool:
    text = (str(goal.get("title") or "") + " "
            + str(goal.get("objective") or ""))
    return (str(goal.get("title") or "").startswith("P2")
            or "自我修改" in text or "修改自身" in text)


class AutonomyLoop:
    def __init__(self, root=".", interval: float = 30.0, tests: str = "",
                 runner=None, allow_rollback: bool = False,
                 max_proposals: int = 3, emit=None,
                 review_required: bool = False,
                 allow_self_modify: bool = False, budget=None):
        self.root = Path(root).resolve()
        self.interval = max(1.0, float(interval or 30.0))
        self.tests = str(tests or "")
        self.store = GoalStore(self.root)
        self.memory = MemoryStore(self.root)
        self.policy = Policy(self.root, max_proposals=max_proposals)
        self.verifier = Verifier(self.root, allow_rollback=allow_rollback)
        self.reviewer = Reviewer(required=review_required)
        self.budget = budget or Budget()
        self.allow_self_modify = bool(allow_self_modify)
        self._runner = runner
        self.emit = emit
        self.dir = self.root / "dgtf_memory" / "autonomy"
        self.dir.mkdir(parents=True, exist_ok=True)
        self.stop_file = self.dir / "STOP"
        self.pause_file = self.dir / "PAUSE"
        self.status_file = self.dir / "status.json"
        self.last_report = {}

    def _user_runner(self, action: dict = None):
        if self._runner is not None:
            return self._runner
        from .runner import run_sa_action

        def _run(a):
            return run_sa_action(a.get("root") or self.root, a)

        return _run

    def stopped(self) -> bool:
        if os.getenv("DGTF_AUTONOMY_STOP", "").strip() in ("1", "true", "yes"):
            return True
        return self.stop_file.exists()

    def paused(self) -> bool:
        return self.pause_file.exists()

    def _write_status(self, data: dict) -> None:
        data = dict(data)
        data["schema"] = "meta_dgtf.autonomy.status.v1"
        data["ts"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        try:
            tmp = self.status_file.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1),
                           encoding="utf-8")
            os.replace(str(tmp), str(self.status_file))
        except Exception:
            pass
        self.last_report = data

    def tick(self) -> dict:
        if self.stopped():
            self._write_status({"state": "stopped", "goal": {}})
            return self.last_report
        if self.paused():
            self._write_status({"state": "paused", "goal": {}})
            return self.last_report
        sensors = collect_sensors(self.root)
        goal = self.policy.next_goal(self.store, sensors, self.memory)
        if not goal:
            self._write_status({"state": "idle",
                                "sensors_summary": {
                                    "anomalies": len(sensors.get("anomalies") or [])},
                                "stats": self.store.stats()})
            return self.last_report
        started = self.store.start(goal["id"])
        action = self.policy.build_task(started, sensors, self.memory)
        worktree = None
        run_root = self.root
        verifier = self.verifier
        cp = {}
        if self.allow_self_modify and _wants_self_modify(started):
            from .worktree import WorktreeManager
            wt = WorktreeManager(self.root).create("goal:" + str(goal.get("id")))
            if wt.get("ok"):
                worktree = wt
                run_root = Path(wt["path"])
                action["root"] = str(run_root)
                verifier = Verifier(run_root, allow_rollback=True)
        cp = verifier.checkpoint("goal:" + str(goal.get("title") or ""))
        result = {}
        _phase_goal = (str(started.get("source") or "").startswith("phase")
                       or "阶段验收" in str(started.get("title") or ""))
        try:
            if _phase_goal:
                from .phase_report import build as _phase_build
                result = _phase_build(run_root, started)
            else:
                result = self._user_runner(action)(action)
        except Exception as exc:  # noqa: BLE001
            result = {"ok": False, "error": "%s: %s"
                      % (type(exc).__name__, str(exc)[:500])}
        budget = self.budget.check(elapsed_s=float(result.get("elapsed_s") or 0),
                                   tokens=int(result.get("tokens") or 0))
        tests = self.tests or str(action.get("tests") or "")
        verified = verifier.verify(goal, result, cp, tests=tests)
        if verified.get("ok") and not budget.get("ok"):
            verified = {"ok": False, "reason": "budget_exceeded",
                        "error": ",".join(budget.get("errors") or []),
                        "evidence": verified.get("evidence") or []}
        if verified.get("ok") and self.reviewer.required:
            review = self.reviewer.review(goal, result, verified)
            verified["review"] = review
            if not review.get("ok"):
                verified = {"ok": False, "reason": "review_rejected",
                            "error": "; ".join(str(x) for x in
                                                (review.get("reasons") or [])),
                            "evidence": verified.get("evidence") or [],
                            "review": review}
        if worktree is not None:
            from .worktree import WorktreeManager
            manager = WorktreeManager(self.root)
            if verified.get("ok"):
                committed = manager.commit(
                    worktree, "autonomy: " + str(goal.get("title")))
                verified["worktree_commit"] = committed
                if not committed.get("ok"):
                    verified = {"ok": False, "reason": "worktree_commit_failed",
                                "error": committed.get("output", "")[:1000],
                                "evidence": verified.get("evidence") or []}
            if verified.get("ok"):
                merged = manager.merge(worktree, "autonomy: " + str(goal.get("title")))
                verified["merge"] = merged
                if not merged.get("ok"):
                    verified = {"ok": False, "reason": "merge_failed",
                                "error": merged.get("output", "")[:1000],
                                "evidence": verified.get("evidence") or []}
                manager.discard(worktree)
            else:
                verified["discarded"] = manager.discard(worktree)
        if verified.get("ok"):
            finished = self.store.finish(goal["id"], "done", result=result,
                                         evidence=verified.get("evidence"))
            lesson = "目标完成：%s" % (goal.get("title") or "")
        else:
            finished = self.store.retry_or_fail(
                goal["id"], str(verified.get("error")
                                or verified.get("reason") or "verify_failed"),
                result=result)
            lesson = "目标未通过：%s；%s" % (
                goal.get("title") or "",
                str(verified.get("error") or verified.get("reason"))[:300])
        self.memory.record(goal, action,
                           "done" if finished.get("status") == "done" else "failed",
                           lesson=lesson, evidence=verified.get("evidence"),
                           cost=float(result.get("elapsed_s") or 0))
        report = {"state": "tick",
                  "goal": {"id": goal.get("id"), "title": goal.get("title"),
                           "status": finished.get("status")},
                  "action": action.get("type"), "verified": verified,
                  "budget": budget,
                  "result_ok": bool(result.get("ok")),
                  "stats": self.store.stats(),
                  "sensors_summary": {
                      "anomalies": len(sensors.get("anomalies") or [])}}
        self._write_status(report)
        if self.emit:
            try:
                self.emit(report)
            except Exception:
                pass
        return report

    def run(self, steps: int = 1, interval: float = None) -> list:
        steps = max(1, int(steps or 1))
        out = []
        for i in range(steps):
            if self.stopped():
                break
            out.append(self.tick())
            if i < steps - 1:
                time.sleep(max(0.0, float(interval if interval is not None
                                          else self.interval)))
        return out

    def status(self) -> dict:
        try:
            if self.status_file.is_file():
                return json.loads(self.status_file.read_text(encoding="utf-8"))
        except Exception:
            pass
        return {"schema": "meta_dgtf.autonomy.status.v1",
                "state": "new", "stats": self.store.stats()}


def run_once(root=".", tests: str = "", runner=None, **kw) -> dict:
    return AutonomyLoop(root, tests=tests, runner=runner, **kw).tick()
