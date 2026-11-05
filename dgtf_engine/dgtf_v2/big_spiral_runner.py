# -*- coding: utf-8 -*-
"""大螺旋外层换路跑器：把“一次路线运行”作为回调，checkpoint 后换路。"""
from typing import Any, Callable


DEFAULT_CANDIDATES = [
    {"route": "descend", "policy": "descend", "entry": "1"},
    {"route": "ascend", "policy": "ascend", "entry": "0"},
    {"route": "dialectic_descend", "policy": "dialectic", "entry": "descend"},
    {"route": "dialectic_ascend", "policy": "dialectic", "entry": "ascend"},
]


class BigSpiralRunner:
    def __init__(self, run_route: Callable[[dict], dict],
                 candidates: list[dict] | None = None,
                 max_attempts: int = 4):
        self.run_route = run_route
        self.candidates = list(candidates or DEFAULT_CANDIDATES)
        self.max_attempts = max(1, int(max_attempts or 1))

    def run(self, question: str) -> dict[str, Any]:
        attempts = []
        for i, cand in enumerate(self.candidates[:self.max_attempts], 1):
            pack = self.run_route({**cand, "question": question, "attempt": i}) or {}
            decision = pack.get("solve_decision") or {}
            stop = bool(decision.get("stop"))
            attempts.append({
                "attempt": i,
                "route": cand.get("route"),
                "policy": cand.get("policy"),
                "entry": cand.get("entry"),
                "solve_decision": decision,
                "stop": stop,
            })
            if stop:
                return {"schema": "dgtf.big_spiral_runner.v1", "stop": True,
                        "attempts": i, "reason": decision.get("reason") or "solve/stop",
                        "tried": attempts, "final": attempts[-1]}
        return {"schema": "dgtf.big_spiral_runner.v1", "stop": False,
                "attempts": len(attempts), "reason": "外层尝试上限未解决",
                "tried": attempts, "final": attempts[-1] if attempts else None}
