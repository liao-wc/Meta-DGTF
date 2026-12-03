# -*- coding: utf-8 -*-
"""SA self-iteration cycle: audit -> plan -> remember -> consolidate."""
from __future__ import annotations

import time

from dgtf_engine.sa import capability_audit, learning_agenda, self_feedback
from dgtf_engine.sa import next_actions
from dgtf_super_agent.src import self_kernel


def run(light: bool = True) -> dict:
    audit = capability_audit.brief()
    actions = next_actions.build(write=True)
    try:
        n = learning_agenda.record_facts("self", {
            "cycle_audit_score": audit.get("score"),
            "cycle_missing": audit.get("missing") or [],
            "cycle_actions": [a.get("id") for a in actions.get("actions") or []],
        }, evidence=["self_cycle"])
    except Exception as exc:  # noqa: BLE001
        n = 0
        err = str(exc)[:200]
    else:
        err = ""
    try:
        self_kernel.append_journal({"type": "self_cycle",
                                    "audit": audit.get("score"),
                                    "facts": n,
                                    "actions": [a.get("id") for a in actions.get("actions") or []]})
    except Exception:
        pass
    summary = None
    if not light:
        try:
            summary = self_feedback.consolidate()
        except Exception as exc:  # noqa: BLE001
            summary = {"ok": False, "error": str(exc)[:200]}
    try:
        from dgtf_super_agent.src import self_messages
        _acts = [str(a.get("title") or a.get("id") or "")
                 for a in (actions.get("actions") or [])][:5]
        self_messages.push_sa(
            "小SA 自检完成：审计分 " + str(audit.get("score"))
            + "，写入事实 " + str(n) + " 条；待办 "
            + ("、".join(_acts) if _acts else "无") + "。",
            kind="self_cycle", refs=["self_cycle"])
    except Exception:  # noqa: BLE001
        pass
    return {"ok": True, "schema": "dgtf.self_cycle.v1",
            "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "audit": audit, "facts_written": n, "facts_error": err,
            "actions": actions.get("actions") or [],
            "memory_summary": summary}


__all__ = ["run"]
