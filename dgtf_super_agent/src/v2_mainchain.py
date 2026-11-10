# -*- coding: utf-8 -*-
"""Super Agent V2 standalone main chain.

This module merges the useful shape of two earlier chains:
  * Super Agent orchestration: phases, tool loops, final answer, auto review.
  * DGTF V2 layer chain: 0/1/both/all lanes, closure, budgeted execution.

It deliberately imports NOTHING from dgtf_engine / DGTF-V2 production chain.
"""
from __future__ import annotations

import json
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

SCHEMA = "meta_dgtf.super_agent.v2_mainchain.v1"
LANES = ("0", "1", "both", "all")
PHASES = ("start", "layers", "synthesize", "review", "final")

NEGATIVE_MARKERS = (
    "复核未通过", "不通过", "未通过", "任务未完成", "未完成关键",
    "存在关键遗漏", "关键步骤缺失", "答案不完整", "答案截断",
    "建议阻断", "不建议通过", "复核失败",
)
POSITIVE_MARKERS = (
    "复核通过", "任务已完成", "任务完成", "整体任务完成", "未发现关键步骤遗漏",
    "未发现遗漏", "不需要修复", "无需修复", "可以交付", "通过复核",
)


def review_is_negative(text: str) -> bool:
    raw = str(text or "")
    if any(p in raw for p in POSITIVE_MARKERS):
        return False
    return any(n in raw for n in NEGATIVE_MARKERS)


@dataclass
class LaneOutcome:
    lane: str
    output: str = ""
    status: str = "done"
    closure: dict = field(default_factory=dict)
    emit: object = None
    tool_events: int = 0
    tools: list = field(default_factory=list)
    tool_details: list = field(default_factory=list)
    error: str = ""


@dataclass
class SuperAgentV2MainChain:
    task: str
    run_id: str = ""
    max_lanes: int = 4
    max_review_repairs: int = 2
    max_lane_retries: int = 1
    state: str = "created"
    lanes: list = field(default_factory=list)
    trace: list = field(default_factory=list)
    answer: str = ""
    review: dict = field(default_factory=dict)
    status: str = "created"
    closure: dict = field(default_factory=dict)
    emit: object = None

    def __post_init__(self):
        if not self.run_id:
            self.run_id = "sa-" + uuid.uuid4().hex[:12]
        self.task = str(self.task or "")
        self.max_lanes = max(1, min(4, int(self.max_lanes or 4)))
        self.max_review_repairs = max(0, int(self.max_review_repairs or 0))
        self._event("chain", "created", {"task": self.task[:500]})

    def _event(self, phase: str, typ: str, data: dict | None = None) -> dict:
        row = {"ts": time.time(), "phase": str(phase), "type": str(typ),
               "data": dict(data or {})}
        self.trace.append(row)
        if callable(self.emit):
            try:
                self.emit(dict(row))
            except Exception:
                pass
        return row

    def _enter(self, phase: str) -> None:
        self.state = phase
        self._event(phase, "phase_start")

    def run_lane(self, executor, lane: str, context: dict) -> LaneOutcome:
        self._enter("layer:" + lane)
        try:
            raw = executor(lane, dict(context)) or {}
            if isinstance(raw, str):
                raw = {"output": raw}
            out = LaneOutcome(
                lane=lane,
                output=str(raw.get("output") or ""),
                status=str(raw.get("status") or "done"),
                closure=dict(raw.get("closure") or {}),
                tool_events=int(raw.get("tool_events") or 0),
                tools=[str(x) for x in (raw.get("tools") or [])],
                tool_details=list(raw.get("tool_details") or []),
                error=str(raw.get("error") or ""),
            )
        except Exception as exc:  # noqa: BLE001
            out = LaneOutcome(lane=lane, status="error",
                              error="%s: %s" % (type(exc).__name__, exc))
        self.lanes.append(out)
        self._event("layer:" + lane, "layer_done", {
            "status": out.status, "chars": len(out.output),
            "tools": list(out.tools), "tool_details": list(out.tool_details),
            "tool_events": out.tool_events, "error": out.error})
        return out

    def synthesize(self) -> str:
        self._enter("synthesize")
        parts = []
        closures = []
        for out in self.lanes:
            if out.output:
                parts.append(out.output.strip())
            if out.closure:
                closures.append(out.closure)
        self.closure = {"lanes": len(self.lanes), "closures": closures}
        self.answer = "\n\n".join(parts).strip()
        self._event("synthesize", "synthesized",
                    {"chars": len(self.answer), "lanes": len(self.lanes)})
        return self.answer

    def _review(self, review_fn, answer: str) -> str:
        try:
            return str(review_fn(answer) or "").strip()
        except Exception as exc:  # noqa: BLE001
            self._event("review", "review_error",
                        {"error": "%s: %s" % (type(exc).__name__, exc)})
            return ""

    def review_and_repair(self, review_fn, repair_fn=None) -> dict:
        self._enter("review")
        reviews = []
        repairs = []
        deltas = []
        current = self.answer
        for attempt in range(self.max_review_repairs + 1):
            review = self._review(review_fn, current)
            negative = review_is_negative(review)
            reviews.append({"attempt": attempt, "review": review,
                            "negative": negative})
            self._event("review", "review", {"attempt": attempt,
                                             "negative": negative,
                                             "text": review[:2000]})
            if not review or not negative or attempt >= self.max_review_repairs or repair_fn is None:
                break
            before = len(current)
            try:
                revised = str(repair_fn(current, review) or "").strip()
            except Exception as exc:  # noqa: BLE001
                self._event("review", "repair_error",
                            {"error": "%s: %s" % (type(exc).__name__, exc)})
                break
            if not revised or revised == current:
                break
            current = revised
            delta = len(current) - before
            deltas.append(delta)
            repairs.append({"attempt": attempt + 1, "before_chars": before,
                            "chars": len(current), "delta": delta})
            self._event("review", "repair", repairs[-1])
        self.answer = current
        self.review = {
            "reviews": reviews,
            "repairs": repairs,
            "review_repairs": len(repairs),
            "repair_deltas": deltas,
            "negative": bool(reviews and reviews[-1].get("negative")),
        }
        return dict(self.review)

    def run(self, executor, review_fn=None, repair_fn=None) -> dict:
        self.status = "running"
        self._enter("layers")
        context = {"task": self.task, "run_id": self.run_id}
        for lane in LANES[:self.max_lanes]:
            out = self.run_lane(executor, lane, context)
            attempts = 0
            while out.status == "error" and attempts < self.max_lane_retries:
                attempts += 1
                self._event("layer:" + lane, "layer_retry",
                            {"attempt": attempts, "error": out.error})
                self.lanes.pop()
                out = self.run_lane(executor, lane, context)
            context["lane:" + lane] = {"status": out.status,
                                       "chars": len(out.output),
                                       "attempts": attempts + 1}
        self.synthesize()
        errors = [{"lane": x.lane, "error": x.error}
                  for x in self.lanes if x.status == "error" or x.error]
        if review_fn is not None and self.answer:
            self.review_and_repair(review_fn, repair_fn)
            self.status = "blocked" if self.review.get("negative") else "done"
        elif errors:
            self.status = "error"
        else:
            self.status = "done"
        self._enter("final")
        self.state = "closed"
        self._event("final", "done", {"status": self.status,
                                      "review_repairs": self.review.get("review_repairs", 0)})
        return self.snapshot()

    def snapshot(self) -> dict:
        return {
            "schema": SCHEMA,
            "run_id": self.run_id,
            "task": self.task,
            "state": self.state,
            "status": self.status,
            "lanes": [
                {"lane": x.lane, "status": x.status,
                 "chars": len(x.output), "tool_events": x.tool_events,
                 "tools": list(x.tools), "tool_details": list(x.tool_details),
                 "error": x.error, "closure": x.closure}
                for x in self.lanes
            ],
            "answer": self.answer,
            "review": dict(self.review),
            "errors": [{"lane": x.lane, "error": x.error}
                       for x in self.lanes if x.error],
            "closure": dict(self.closure),
            "trace": list(self.trace),
        }

    def persist(self, path) -> str:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(self.snapshot(), ensure_ascii=False, indent=1),
                     encoding="utf-8")
        return str(p)
