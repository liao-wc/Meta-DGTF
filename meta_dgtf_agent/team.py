# -*- coding: utf-8 -*-
"""AgentTeam：多个独立 Agent 并行处理同一目标。"""
from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor, as_completed


class AgentTeam:
    def __init__(self, agents, max_workers: int = 4):
        # agents: list of (name, AgentService)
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
