# -*- coding: utf-8 -*-
"""All feedback classes route to the SA user message inbox."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import self_messages  # noqa: E402
from dgtf_engine.sa import self_iteration  # noqa: E402
from dgtf_super_agent.src import autonomy_driver  # noqa: E402


def test_iteration_feedback_goes_to_inbox(monkeypatch):
    rows = []

    def fake(text, kind="proactive", refs=None):
        rows.append((str(kind), str(text), list(refs or [])))
        return {"ok": True, "message": {"seq": len(rows)}}

    monkeypatch.setattr(self_messages, "push_sa", fake)
    self_iteration._push_feedback("self-iteration feedback", kind="self_iteration")
    assert rows and rows[-1][0] == "self_iteration"
    assert "self-iteration feedback" in rows[-1][1]


def test_mission_feedback_goes_to_inbox(monkeypatch):
    rows = []

    def fake(text, kind="proactive", refs=None):
        rows.append((str(kind), str(text), list(refs or [])))
        return {"ok": True, "message": {"seq": len(rows)}}

    monkeypatch.setattr(self_messages, "push_sa", fake)
    autonomy_driver._record_mission_outcome({
        "mission_id": "m-test", "goal": "测试目标",
        "status": "done", "stop_reason": "budget_steps",
        "steps_done": 1, "permission": "read-only"})
    assert rows and rows[-1][0] == "mission"
    assert "测试目标" in rows[-1][1]
