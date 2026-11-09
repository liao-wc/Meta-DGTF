# -*- coding: utf-8 -*-
"""多 Agent：四个层子 Agent + 一个总 Agent（总 Agent 也跑四层）。"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from .contracts import AgentGoal, Phase
from .scheduler import AgentPlan


def phase_plan(goal: AgentGoal, phase: str):
    """子 Agent 计划：只执行对应 0/1/both/all 一步。"""
    full = AgentPlan.four_phase(goal)
    want = str(phase)
    steps = [s for s in full.steps if str(s.phase.value) == want]
    if not steps:
        raise ValueError("unknown phase: " + want)
    return AgentPlan(goal=goal, steps=steps, stop_reason="phase_done")


class HierarchicalTeam:
    """四层子 Agent + 总 Agent。

    - phase_services：0 / 1 / both / all 各一个 AgentService
    - total_service：完整四阶段 AgentService（也执行 0/1/both/all）
    - run() 并行执行全部服务
    """

    PHASES = ("0", "1", "both", "all")

    def __init__(self, phase_services: dict, total_service,
                 max_workers: int = 5):
        missing = [p for p in self.PHASES if p not in (phase_services or {})]
        if missing:
            raise ValueError("missing phase services: " + ",".join(missing))
        self.phase_services = dict(phase_services)
        self.total_service = total_service
        self.max_workers = max(1, int(max_workers or 1))

    @classmethod
    def create(cls, phase_executors: dict, total_executor, state_dir,
               max_workers: int = 5):
        from .service import AgentService
        from pathlib import Path
        root = Path(state_dir)
        services = {}
        for phase, executor in phase_executors.items():
            services[phase] = AgentService(
                executor,
                plan_factory=(lambda g, p=phase: phase_plan(g, p)),
                state_dir=root / ("phase-" + phase),
            )
        total = AgentService(
            total_executor,
            state_dir=root / "total",
        )
        return cls(services, total, max_workers=max_workers)

    def run(self, question: str, resume: bool = False) -> dict:
        t0 = time.time()

        def _one(name, svc, **kw):
            try:
                return name, {"ok": True, "report": svc.run(question, **kw)}
            except Exception as exc:  # noqa: BLE001
                return name, {"ok": False,
                              "error": "%s: %s" % (type(exc).__name__, exc)}

        jobs = [("total", self.total_service)]
        jobs.extend((phase, self.phase_services[phase]) for phase in self.PHASES)
        results = {}
        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futs = [pool.submit(_one, name, svc) for name, svc in jobs]
            for fut in as_completed(futs):
                name, res = fut.result()
                results[name] = res
        total = (results.get("total") or {}).get("report") or {}
        phases = {p: (results.get(p) or {}).get("report") or {}
                  for p in self.PHASES}
        done = sum(1 for p in self.PHASES
                   if phases[p].get("status") == "done")
        return {
            "schema": "meta_dgtf_agent.hierarchical.v1",
            "question": question,
            "wall_s": round(time.time() - t0, 3),
            "total": total,
            "phases": phases,
            "phase_done": done,
            "phase_failed": len(self.PHASES) - done,
            "total_done": total.get("status") == "done",
            "total_steps": [s.get("step_id") for s in (total.get("steps") or [])],
        }

class AgentTeam:
    """同构 Agent 并行：每个 Agent 都跑完整计划。"""

    def __init__(self, agents, max_workers: int = 4):
        self.agents = list(agents or [])
        self.max_workers = max(1, int(max_workers or 1))

    def run(self, question: str, resume: bool = False) -> dict:
        t0 = time.time()
        results = {}

        def _one(name, svc):
            try:
                return name, {"ok": True, "report": svc.run(question, resume=resume)}
            except Exception as exc:  # noqa: BLE001
                return name, {"ok": False,
                              "error": "%s: %s" % (type(exc).__name__, exc)}

        with ThreadPoolExecutor(max_workers=self.max_workers) as pool:
            futs = [pool.submit(_one, name, svc) for name, svc in self.agents]
            for fut in as_completed(futs):
                name, res = fut.result()
                results[name] = res
        done = sum(1 for r in results.values()
                   if r.get("ok") and (r.get("report") or {}).get("status") == "done")
        return {
            "schema": "meta_dgtf_agent.team.v1",
            "question": question,
            "n": len(results),
            "done": done,
            "failed": len(results) - done,
            "wall_s": round(time.time() - t0, 3),
            "agents": results,
        }
