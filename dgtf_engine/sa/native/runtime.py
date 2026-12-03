# -*- coding: utf-8 -*-
"""Native DGTF runtime: original LayerScheduler + JumpStack + four-layer contracts.

This is the architecture core that Super Agent uses for non-chat task paths:
- knowledge plane: MemoryLake (only numeric priors/outcomes)
- control plane: LayerScheduler (skip/jump/policy) + JumpStack (parent/child frames)
- execution plane: four-layer contracts with validate_result hard gates.
"""
from __future__ import annotations

import time
from pathlib import Path

from dgtf_super_agent.src.dgtf_v2_port.contracts import (
    Budget, ENTRY_ORDER, LAYER_CONTRACTS, LayerResult, validate_result)
from dgtf_super_agent.src.dgtf_v2_port.layer_state_machine import LayerScheduler
from dgtf_super_agent.src.dgtf_v2_port.memory import MemoryLake

from .executor import LayerExecutor, ReferenceExecutor, _view_from_result
from .compose import compose_answer
from .quality import score_native
from .scheduler import run_scheduler_v2

SCHEMA = "meta_dgtf.native.v1"

class DGTFNativeRuntime:
    def __init__(self, question: str, *, route=None,
                 executor: LayerExecutor | None = None,
                 memory: MemoryLake | None = None,
                 policy: str = "dialectic",
                 dialectic_entry: str = "descend",
                 max_tokens: int = 20000, max_calls: int = 12,
                 max_rounds: int = 12, max_steps: int = 12,
                 max_wall_s: float = 180.0,
                 max_cost_cny: float = 1.0,
                 evidence: list | None = None,
                 run_id: str = "", control: str = "layer_scheduler"):
        self.question = str(question or "")
        self.route = [str(x) for x in (route or ENTRY_ORDER)]
        self.executor = executor or ReferenceExecutor()
        self.memory = memory or MemoryLake()
        self.ls = LayerScheduler(
            self.question, route=self.route, enforce=True,
            entry_policy=str(policy or "dialectic"),
            auto_jump=True, dialectic_entry=str(dialectic_entry or "descend"))
        self.budget = Budget(max_tokens=int(max_tokens),
                             max_calls=int(max_calls),
                             max_rounds=int(max_rounds))
        self.max_steps = max(1, int(max_steps))
        self.max_wall_s = max(0.0, float(max_wall_s or 0))
        self.max_cost_cny = max(0.0, float(max_cost_cny or 0))
        self.cost_cny = 0.0
        self.evidence = list(evidence or [])
        self.run_id = str(run_id or ("native-" + str(int(time.time()))))
        self.results: dict[str, LayerResult] = {}
        self.history: list[LayerResult] = []
        self.views: dict[str, dict] = {}
        self.rounds: dict[str, int] = {}
        self.steps = 0
        self.status = "running"
        self.error = ""
        self.control = str(control or "layer_scheduler")
        try:
            self.recall = list(self.memory.retrieve(self.question, k=8))
        except Exception:
            self.recall = []

    def _next_layer(self) -> str:
        for _ in range(64):
            e = self.ls.jump_stack.next_layer()
            if e:
                return e
            pj = self.ls.take_policy_jump()
            if pj:
                if pj.get("queued"):
                    self.ls.jump_policy(str(pj.get("target") or ""),
                                        str(pj.get("why") or "policy plan"))
                continue
            if self.ls.jump_stack.root_done():
                return ""
            return ""
        return ""

    def _append_added(self, added) -> None:
        cur = self.ls.jump_stack.current() or {}
        order = cur.get("order")
        if not isinstance(order, list):
            return
        for a in (added or []):
            if a not in order:
                order.append(a)

    def _apply_state_moves(self, entry: str) -> None:
        # after_layer already calls auto_jump/auto_layer_reentry; additionally
        # ask the state machine for an arbitrary next layer when none is pending.
        try:
            if not self.ls.pending_jumps and not self.ls.pending_policy_jumps:
                self.ls.auto_request(entry)
        except Exception:
            pass
        try:
            self.ls.auto_policy_request(entry)
            pj = self.ls.take_policy_jump()
            if pj and not self.ls.pending_jumps:
                self.ls.jump_policy(str(pj.get("target") or ""),
                                    str(pj.get("why") or "policy plan"))
        except Exception:
            pass
        # request_jump already pushed the frame; clear the pending record.
        try:
            while self.ls.take_jump():
                pass
        except Exception:
            pass

    def _quality(self) -> float:
        closure = dict((self.results.get("all").artifacts if "all" in self.results else {}) or {})
        coverage = float(self.views.get("1", {}).get("coverage") or 0.0)
        if not coverage:
            ans = self.views.get("1", {}).get("candidates") or []
            coverage = 1.0 if ans else 0.0
        closed = 1.0 if (closure.get("decision") and closure.get("actions")
                         and closure.get("not_do")
                         and closure.get("residual_risks")
                         and closure.get("provenance")) else 0.0
        return max(0.0, min(1.0, 0.5 * coverage + 0.4 * closed))

    def run(self) -> dict:
        if self.control in ("scheduler", "scheduler_v2"):
            out = run_scheduler_v2(
                self.question, self.executor, self.memory,
                max_tokens=self.budget.max_tokens,
                max_calls=self.budget.max_calls,
                max_rounds=self.budget.max_rounds,
                max_steps=self.max_steps,
                max_wall_s=self.max_wall_s,
                max_cost_cny=self.max_cost_cny,
                run_id=self.run_id)
            out["memory_recall"] = list(self.recall)
            return out
        t0 = time.time()
        _t_wall = time.time()
        while self.steps < self.max_steps:
            if self.max_wall_s and (time.time() - _t_wall) > self.max_wall_s:
                self.status = "blocked"
                self.error = "wall_budget_exhausted"
                break
            entry = self._next_layer()
            if not entry:
                break
            self.steps += 1
            try:
                decision = self.ls.before_layer(entry, self.views)
            except Exception as exc:  # noqa: BLE001
                self.error = "before_layer: %s" % str(exc)[:200]
                self.status = "blocked"
                break
            if str(decision.get("action") or "") == "skip":
                continue
            if self.max_wall_s and (time.time() - _t_wall) > self.max_wall_s:
                self.status = "blocked"
                self.error = "wall_budget_exhausted"
                break
            if self.max_cost_cny and self.cost_cny >= self.max_cost_cny:
                self.status = "blocked"
                self.error = "cost_budget_exhausted"
                break
            if not self.budget.can(1, 1, 1):
                self.status = "blocked"
                self.error = "budget_exhausted"
                break
            ctx = {"question": self.question, "entry": entry,
                   "rounds": dict(self.rounds), "results": dict(self.results),
                   "views": dict(self.views), "run_id": self.run_id,
                   "memory_recall": list(self.recall),
                   "evidence": list(self.evidence)}
            try:
                result = self.executor.execute(entry, ctx)
                validate_result(LAYER_CONTRACTS[entry], result)
            except Exception as exc:  # noqa: BLE001
                self.status = "blocked"
                self.error = "%s: %s" % (type(exc).__name__, str(exc)[:300])
                break
            if not self.budget.can(result.calls, result.tokens, 1):
                self.status = "blocked"
                self.error = "budget_insufficient"
                break
            self.budget.spend(result.calls, result.tokens, 1)
            self.cost_cny = max(self.cost_cny,
                                float(getattr(self.executor, "cost_cny", 0.0) or 0.0))
            if self.max_cost_cny and self.cost_cny >= self.max_cost_cny:
                self.status = "blocked"
                self.error = "cost_budget_exhausted"
                break
            self.results[entry] = result
            self.history.append(result)
            view = _view_from_result(entry, result)
            self.views[entry] = view
            self.rounds[entry] = int(self.rounds.get(entry, 0)) + 1
            try:
                self.ls.mark_executed(entry, self.rounds[entry])
            except Exception:
                pass
            try:
                added = self.ls.after_layer(entry, view)
                self._append_added(added)
            except Exception as exc:  # noqa: BLE001
                self.error = "after_layer: %s" % str(exc)[:200]
                self.status = "blocked"
                break
            try:
                self.memory.append(
                    run_id=self.run_id, plane="episodic", layer=entry,
                    kind="layer_result", key="run:%s:%s" % (self.run_id, entry),
                    payload={"entry": entry, "rounds": self.rounds[entry],
                             "artifacts_keys": sorted(view.keys()),
                             "flags": list(result.flags)},
                    provenance=list(result.provenance)[:20],
                    support=[], confidence=0.5)
            except Exception:
                pass
            try:
                self.memory.record_outcome(
                    run_id=self.run_id,
                    template="%s:r%d" % (entry, self.rounds[entry]),
                    quality=self._quality(),
                    calls=int(result.calls), tokens=int(result.tokens),
                    success=True)
            except Exception:
                pass
            self._apply_state_moves(entry)
            if "all" in self.results and self.ls.jump_stack.root_done():
                break
            if self.ls.should_stop():
                break
        try:
            self.memory.consolidate(self.run_id, min_support=2)
        except Exception:
            pass
        try:
            self.ls.settle_jump_stack(list(self.results))
        except Exception:
            pass
        # A state-driven jump can bypass the root policy's queue index; when
        # the endpoint layer completed, settle it on the current (root) frame
        # so parent/child frames agree with the trace.
        if "all" in self.results:
            try:
                if not self.ls.jump_stack.root_done():
                    self.ls.jump_stack.on_executed("all")
            except Exception:
                pass
        if self.status == "running":
            self.status = "done" if ("all" in self.results
                                     and not self.error) else "partial"
        closure = dict((self.results.get("all").artifacts
                        if "all" in self.results else {}) or {})
        _answers = list(self.views.get("1", {}).get("candidates") or [])
        _synthesis = ""
        if "both" in self.results:
            _synthesis = str((self.results["both"].artifacts or {}).get("synthesis") or "")
        answer = compose_answer(closure, _answers, _synthesis)
        ok = self.status == "done" and bool(answer.strip())
        snap = {
            "schema": SCHEMA,
            "control_plane": "layer_scheduler",
            "run_id": self.run_id,
            "question": self.question,
            "route": list(self.route),
            "status": self.status,
            "ok": ok,
            "error": self.error,
            "answer": answer,
            "answer_sections": {"answers_n": len(_answers), "synthesis": bool(_synthesis), "decision": bool(closure.get("decision"))},
            "closure": closure,
            "steps": self.steps,
            "results": {k: v.to_dict() for k, v in self.results.items()},
            "history": [r.to_dict() for r in self.history],
            "views": dict(self.views),
            "budget": self.budget.to_dict(),
            "max_wall_s": self.max_wall_s,
            "max_cost_cny": self.max_cost_cny,
            "cost_cny": round(self.cost_cny, 6),
            "evidence_n": len(self.evidence),
            "memory": self.memory.stats(),
            "memory_recall": list(self.recall),
            "layer_scheduler": self.ls.snapshot(),
            "frames": dict((self.ls.snapshot() or {}).get("jump_stack") or {}),
            "elapsed_s": round(time.time() - t0, 3),
        }
        snap["quality"] = score_native(snap)
        return snap


def run_native(question: str, ctx: dict = None, *, executor=None,
               root=None, emit=None) -> dict:
    c = dict(ctx or {})
    route = c.get("route") or c.get("arch_route") or ENTRY_ORDER
    if isinstance(route, str):
        route = [x.strip() for x in route.split(",") if x.strip()]
    memory = c.get("memory_lake")
    if memory is None:
        try:
            mem_path = (Path(root or ".") / "dgtf_memory" / "native"
                        / "memory.jsonl")
            mem_path.parent.mkdir(parents=True, exist_ok=True)
            memory = MemoryLake(mem_path)
        except Exception:
            memory = MemoryLake()
    rt = DGTFNativeRuntime(
        question, route=route, executor=executor, memory=memory,
        policy=str(c.get("policy") or "dialectic"),
        dialectic_entry=str(c.get("dialectic_entry") or "descend"),
        max_tokens=int(c.get("max_tokens") or 20000),
        max_calls=int(c.get("max_calls") or 12),
        max_rounds=int(c.get("max_rounds") or 12),
        max_steps=int(c.get("max_steps") or 12),
        max_wall_s=float(c.get("max_wall_s") or c.get("native_max_wall_s") or 180.0),
        max_cost_cny=float(c.get("max_cost_cny") or c.get("native_max_cost_cny") or __import__("os").getenv("DGTF_SA_NATIVE_MAX_COST_CNY", "1.0") or 1.0),
        evidence=list(c.get("native_evidence") or c.get("evidence") or []),
        run_id=str(c.get("run_id") or ""),
        control=str(c.get("control") or c.get("native_control")
                     or "layer_scheduler"))
    out = rt.run()
    if emit:
        try:
            for row in (out.get("layer_scheduler", {}).get("trace") or [])[-30:]:
                emit({"type": "native_layer", "layer": row.get("layer"),
                      "action": row.get("action"),
                      "why": row.get("why")})
        except Exception:
            pass
    return out
