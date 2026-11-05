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
        for i in range(1, self.max_attempts + 1):
            # 有 selector 时按当前状态选；没有时保留固定循环（兼容旧测试）。
            if i == 1 or self.selector is None:
                cand = self.candidates[(i - 1) % len(self.candidates)]
            else:
                cand = self.selector(pack, attempts, self.candidates) or \
                    self.candidates[(i - 1) % len(self.candidates)]
            pack = self.run_route({**cand, "question": question, "attempt": i}) or {}
            decision = pack.get("solve_decision") or {}
            stop = bool(decision.get("stop"))
            paused = bool(decision.get("paused"))
            attempts.append({
                "attempt": i,
                "route": cand.get("route"),
                "policy": cand.get("policy"),
                "entry": cand.get("entry"),
                "solve_decision": decision,
                "stop": stop,
                "paused": paused,
            })
            if paused and not stop:
                ck = pack.get("_resume_ckpt") or pack.get("resume_ckpt")
                if self.resume_route and ck and i < self.max_attempts:
                    rp = self.resume_route({**cand, "question": question,
                                            "attempt": i + 1,
                                            "resume_ckpt": ck, "resume": True}) or {}
                    rd = rp.get("solve_decision") or {}
                    rec = {"attempt": i + 1, "route": cand.get("route"),
                           "policy": cand.get("policy"), "entry": cand.get("entry"),
                           "solve_decision": rd, "stop": bool(rd.get("stop")),
                           "paused": bool(rd.get("paused")), "resume_of": i}
                    attempts.append(rec)
                    if rec["stop"]:
                        return {"schema": "dgtf.big_spiral_runner.v1", "stop": True,
                                "attempts": i + 1, "reason": rd.get("reason") or "resume 后停止",
                                "tried": attempts, "final": rec}
                    return {"schema": "dgtf.big_spiral_runner.v1", "stop": False,
                            "paused": True, "action": "resume", "attempts": i + 1,
                            "reason": "resume 后仍截断/未解决", "tried": attempts,
                            "final": rec}
                return {"schema": "dgtf.big_spiral_runner.v1", "stop": False,
                        "paused": True, "action": "resume", "attempts": i,
                        "reason": "预算截断：恢复原路线，不换路",
                        "tried": attempts, "final": attempts[-1]}
            if stop:
                return {"schema": "dgtf.big_spiral_runner.v1", "stop": True,
                        "attempts": i, "reason": decision.get("reason") or "solve/stop",
                        "tried": attempts, "final": attempts[-1]}
        return {"schema": "dgtf.big_spiral_runner.v1", "stop": False,
                "attempts": len(attempts), "reason": "外层尝试上限未解决",
                "tried": attempts, "final": attempts[-1] if attempts else None}
