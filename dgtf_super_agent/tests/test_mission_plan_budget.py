# -*- coding: utf-8 -*-
"""Plan budget: first-step timeout becomes blocked/plan_timeout."""
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import autonomy_driver as drv  # noqa: E402
from dgtf_super_agent.src import autonomy_loop as loop  # noqa: E402


def _state(**over):
    st = loop.new_state("plan budget probe", max_steps=1)
    st["status"] = loop.STATUS_RUNNING
    st["step_timeout_s"] = 90.0
    st["plan_budget_s"] = 1.0
    st["plan_used"] = False
    st["actions"] = []
    st["permission"] = "read-only"
    st["root"] = "."
    st["dry_run"] = False
    st.update(over)
    return st


def test_first_plan_timeout_is_plan_timeout():
    def slow(_):
        time.sleep(5)
        return {"ok": True, "progress": True, "note": "late"}

    t0 = time.time()
    out = drv._tick_one(_state(), slow, lambda: True, time.time())
    elapsed = time.time() - t0
    assert elapsed < 3.0
    assert out["status"] == loop.STATUS_BLOCKED
    assert out["stop_reason"] == "plan_timeout"
    assert out["plan_ms"] == 1000
    assert "规划超时" in str(out["history"][-1]["note"])


def test_deterministic_actions_skip_plan_budget():
    st = _state(actions=[{"op": "status_probe"}], plan_budget_s=0.2)

    def fast(_):
        return {"ok": True, "progress": True, "note": "actions:ok",
                "output": "ok"}

    out = drv._tick_one(st, fast, lambda: True, time.time())
    assert out["status"] == loop.STATUS_DONE
    assert out["step"] == 1
