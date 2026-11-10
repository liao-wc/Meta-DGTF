# -*- coding: utf-8 -*-
"""Output Composer：把 Agent outcomes 收束成可读报告。"""
from __future__ import annotations

import json

from .state import AgentState


class OutputComposer:
    def compose(self, state: AgentState) -> dict:
        last = state.outcomes[-1] if state.outcomes else None
        evidence = []
        for o in state.outcomes:
            evidence.extend(o.evidence or [])
        steps = []
        for o in state.outcomes:
            steps.append({"step_id": o.step_id, "ok": o.ok,
                          "summary": o.summary, "errors": o.errors})
        return {
            "schema": "meta_dgtf_agent.report.v1",
            "run_id": state.run_id,
            "goal": state.goal.question,
            "status": state.status.value,
            "answer": (last.summary if last else ""),
            "stop_reason": state.stop_reason,
            "approval_id": str((((last.data or {}) if last else {}).get("approval_id")) or ""),
            "steps": steps,
            "evidence": evidence[:40],
            "unresolved_carry": list(state.carry or []),
        }

    def render_markdown(self, state: AgentState) -> str:
        d = self.compose(state)
        lines = ["# Meta-DGTF-Agent 报告", "", "## 目标", d["goal"], "",
                 "## 状态", "%s · 停止原因：%s" % (d["status"], d["stop_reason"]),
                 "", "## 收束答案", d["answer"] or "（无收束答案）", "",
                 "## 过程"]
        for s in d["steps"]:
            lines.append("- [%s] %s %s" % (
                s["step_id"], "OK" if s["ok"] else "FAIL", s["summary"][:200]))
        lines += ["", "## 未决 / carry"]
        if d["unresolved_carry"]:
            for c in d["unresolved_carry"]:
                lines.append("- " + c)
        else:
            lines.append("- 无")
        lines += ["", "## 证据数", str(len(d["evidence"]))]
        return "\n".join(lines) + "\n"

    def render_json(self, state: AgentState) -> str:
        return json.dumps(self.compose(state), ensure_ascii=False, indent=2)
