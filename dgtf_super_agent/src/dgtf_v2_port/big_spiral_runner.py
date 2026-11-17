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
                 max_attempts: int = 4,
                 selector: Callable[[dict, list, list], dict | None] | None = None,
                 resume_route: Callable[[dict], dict] | None = None):
        self.run_route = run_route
        self.candidates = list(candidates or DEFAULT_CANDIDATES)
        self.max_attempts = max(1, int(max_attempts or 1))
        self.selector = selector
        self.resume_route = resume_route

    def run(self, question: str) -> dict[str, Any]:
        attempts = []
        pack = {}
        cand = None
        resume_ck = ""
        i = 0
        while i < self.max_attempts:
            i += 1
            if resume_ck:
                # 同一路线续跑，不换候选。
                cand = {**(cand or {}), "resume_ckpt": resume_ck, "resume": True}
                runner = self.resume_route or self.run_route
            else:
                if i == 1 or self.selector is None:
                    cand = self.candidates[(i - 1) % len(self.candidates)]
                else:
                    cand = self.selector(pack, attempts, self.candidates) or \
                        self.candidates[(i - 1) % len(self.candidates)]
                runner = self.run_route
            pack = runner({**cand, "question": question, "attempt": i}) or {}
            decision = pack.get("solve_decision") or {}
            stop = bool(decision.get("stop"))
            paused = bool(decision.get("paused"))
            rec = {
                "attempt": i,
                "route": cand.get("route"),
                "policy": cand.get("policy"),
                "entry": cand.get("entry"),
                "solve_decision": decision,
                "stop": stop,
                "paused": paused,
                "oracle_family": cand.get("oracle_family"),
                "oracle_action": cand.get("oracle_action"),
                "oracle_probe": cand.get("oracle_probe") or {},
            }
            if resume_ck:
                rec["resume_of"] = i - 1
            attempts.append(rec)
            if paused and not stop:
                ck = pack.get("_resume_ckpt") or pack.get("resume_ckpt")
                if self.resume_route and ck and i < self.max_attempts:
                    resume_ck = ck
                    continue
                return {"schema": "dgtf.big_spiral_runner.v1", "stop": False,
                        "paused": True, "action": "resume", "attempts": i,
                        "reason": "预算截断：恢复原路线，不换路",
                        "tried": attempts, "final": attempts[-1]}
            resume_ck = ""
            if stop:
                return {"schema": "dgtf.big_spiral_runner.v1", "stop": True,
                        "attempts": i, "reason": decision.get("reason") or "solve/stop",
                        "tried": attempts, "final": attempts[-1]}
        return {"schema": "dgtf.big_spiral_runner.v1", "stop": False,
                "attempts": len(attempts), "reason": "外层尝试上限未解决",
                "tried": attempts, "final": attempts[-1] if attempts else None}
