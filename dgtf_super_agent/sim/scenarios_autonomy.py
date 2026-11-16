"""自主循环的状态机仿真：给一串环境观察，检查状态轨迹与停止原因。

判据只看三件事：
1. 停止原因是否与预期一致（budget_steps / failures / no_progress / env_unavailable / goal_done）；
2. 步数与 history 自洽（每步都有记录，step 不超预算）；
3. 观察序列跑完但目标未达成时，状态必须仍是 running —— 不许假装完成。
"""
from __future__ import annotations

from dataclasses import dataclass, field

from dgtf_super_agent.src import autonomy_loop as loop

from .trace import Trace


@dataclass
class LoopCase:
    cid: str
    obs: list = field(default_factory=list)
    budget: dict = field(default_factory=dict)
    want_status: str = ""
    want_reason: str = ""


def _ok(progress=True, note=""):
    return {"env_available": True, "result": {"ok": True, "progress": progress, "note": note}}


def _fail(note=""):
    return {"env_available": True, "result": {"ok": False, "progress": False, "note": note}}


def _down():
    return {"env_available": False}


def _goal_done():
    return {"env_available": True, "goal_done": True}


def build_loop_matrix():
    return [
        LoopCase("L-budget", [_ok()] * 6, {"max_steps": 5},
                 want_status=loop.STATUS_DONE, want_reason="budget_steps"),
        LoopCase("L-goal-done", [_ok(), _goal_done()], {"max_steps": 5},
                 want_status=loop.STATUS_DONE, want_reason="goal_done"),
        LoopCase("L-failures", [_fail(), _fail(), _fail()], {"max_failures": 2},
                 want_status=loop.STATUS_BLOCKED, want_reason="failures"),
        LoopCase("L-no-progress", [_ok(False)] * 3, {"no_progress_limit": 2},
                 want_status=loop.STATUS_PAUSED, want_reason="no_progress"),
        LoopCase("L-env-block", [_down()] * 8, {"max_wait_s": 90, "wait_backoff_s": 30},
                 want_status=loop.STATUS_BLOCKED, want_reason="env_unavailable"),
        LoopCase("L-env-recover", [_down(), _down()] + [_ok()] * 5,
                 {"max_steps": 4, "max_wait_s": 300},
                 want_status=loop.STATUS_DONE, want_reason="budget_steps"),
        LoopCase("L-zero-budget", [_ok()], {"max_steps": 0},
                 want_status=loop.STATUS_DONE, want_reason="budget_steps"),
        LoopCase("L-fail-then-ok", [_fail()] + [_ok()] * 5, {"max_steps": 5},
                 want_status=loop.STATUS_DONE, want_reason="budget_steps"),
        LoopCase("L-progress-resets", [_ok(False), _ok(True), _ok(False), _ok(False)],
                 {"no_progress_limit": 2, "max_steps": 4},
                 want_status=loop.STATUS_DONE, want_reason="budget_steps"),
        LoopCase("L-budget-with-failures", [_fail()], {"max_steps": 1},
                 want_status=loop.STATUS_BLOCKED, want_reason="budget_steps_failed"),
        LoopCase("L-not-fake-done", [_ok()], {"max_steps": 4},
                 want_status=loop.STATUS_RUNNING, want_reason=""),
        LoopCase("L-fail-single-not-blocked", [_fail()], {"max_failures": 2, "max_steps": 4},
                 want_status=loop.STATUS_RUNNING, want_reason=""),
    ]


def run_loop_case(case: LoopCase):
    tr = Trace()
    st = loop.new_state("仿真目标", **case.budget)
    st["status"] = loop.STATUS_RUNNING
    now = 1000.0
    for i, obs in enumerate(case.obs):
        now += 1.0
        act = loop.decide(st, obs)
        tr.add("decide", i=i, action=act["action"], reason=act["reason"],
               step=st.get("step"), failures=st.get("failures"),
               no_progress=st.get("no_progress"), wait_s=st.get("wait_s"))
        res = (obs.get("result") or {}) if act["action"] == loop.ACTION_CONTINUE else {}
        st = loop.apply(st, act, res, now=now)
        if st["status"] in (loop.STATUS_DONE, loop.STATUS_BLOCKED, loop.STATUS_PAUSED):
            tr.add("terminal", status=st["status"], reason=st.get("stop_reason"),
                   step=st.get("step"))
            break
    tr.add("final", status=st["status"], reason=st.get("stop_reason"),
           step=st.get("step"), history=len(st.get("history") or []))

    detail = {"status": st["status"], "reason": st.get("stop_reason"),
              "step": st.get("step"), "history": len(st.get("history") or [])}
    ok = True
    why = []
    if case.want_status and st["status"] != case.want_status:
        ok = False
        why.append("status=%s want=%s" % (st["status"], case.want_status))
    if case.want_reason and str(st.get("stop_reason") or "") != case.want_reason:
        ok = False
        why.append("reason=%s want=%s" % (st.get("stop_reason"), case.want_reason))
    max_steps = int((st.get("budget") or {}).get("max_steps") or 0)
    if int(st.get("step") or 0) > max_steps:
        ok = False
        why.append("step 超预算 %s>%s" % (st.get("step"), max_steps))
    continues = len([h for h in st.get("history") or []
                     if h.get("action") == loop.ACTION_CONTINUE])
    if continues != int(st.get("step") or 0):
        ok = False
        why.append("history 与 step 不自洽：%s vs %s" % (continues, st.get("step")))
    detail["why"] = why
    return {"ok": ok, "trace": tr, "detail": detail, "cid": case.cid}
