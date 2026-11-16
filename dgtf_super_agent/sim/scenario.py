"""场景与矩阵：把"任务形态 × 故障注入 × 种子"变成可重放的用例。

两层：
- **A 层（决策谓词）**：直接调 SA 的 `_needs_fallback` / `_fixed_subroute_reason`，
  对照一份**独立写的契约 oracle**（按文档语义手写，不抄实现），查实现有没有跑偏。
- **B 层（策略端到端）**：用 `AnswerPolicy` 真跑，LLM 走脚本替身、DSH 走假状态机，
  检查"能不能收敛成答案、坏输入会不会崩、会不会偷偷去连 DSH"。

注意：oracle 与实现不一致时，**先判红**，由人判断是"判据过时"还是"实现跑偏"。
"""
from __future__ import annotations

import os
import tempfile
import time
from dataclasses import dataclass, field

from .clock import VirtualClock
from .dsh import FakeDSH
from .llm import LLMFactory
from .ports import bind, reset_sa_caches
from .trace import Trace


# ── 快照形态 ────────────────────────────────────────────────────────
SNAPSHOT_SHAPES = {
    "clean": {"status": "done", "answer": "一份正常答案", "review": {"negative": False}, "skipped": []},
    "blocked": {"status": "blocked", "answer": "", "review": {"negative": False}, "skipped": []},
    "empty_answer": {"status": "done", "answer": "   ", "review": {"negative": False}, "skipped": []},
    "negative_review": {"status": "done", "answer": "答案", "review": {"negative": True}, "skipped": []},
    "skipped_both": {"status": "done", "answer": "答案", "review": {"negative": False}, "skipped": ["both"]},
    "skipped_all": {"status": "done", "answer": "答案", "review": {"negative": False}, "skipped": ["all"]},
    "skipped_lane0": {"status": "done", "answer": "答案", "review": {"negative": False}, "skipped": ["0"]},
    "running": {"status": "running", "answer": "部分答案", "review": {}, "skipped": []},
    "no_review_key": {"status": "done", "answer": "答案", "skipped": []},
    "task_fixed_hint": {"status": "blocked", "answer": "", "review": {"negative": False}, "skipped": []},
}

TASKS = {
    "task_fixed_hint": "用固定四层跑一遍",
    "skipped_other": "普通问题",
}

# ── 故障注入（只改快照/任务，不碰实现）────────────────────────────
def _f_none(snap, task):
    return dict(snap), task


def _f_strip_answer(snap, task):
    s = dict(snap)
    s["answer"] = ""
    return s, task


def _f_status_running(snap, task):
    s = dict(snap)
    s["status"] = "running"
    return s, task


def _f_review_negative(snap, task):
    s = dict(snap)
    s["review"] = {"negative": True}
    return s, task


def _f_review_missing(snap, task):
    s = dict(snap)
    s.pop("review", None)
    return s, task


def _f_skipped_both(snap, task):
    s = dict(snap)
    s["skipped"] = ["both"]
    return s, task


def _f_task_keyword(snap, task):
    return dict(snap), "请用固定四层执行"


def _f_whitespace_answer(snap, task):
    s = dict(snap)
    s["answer"] = "\n\t "
    return s, task


FAULTS = {
    "none": _f_none,
    "strip_answer": _f_strip_answer,
    "status_running": _f_status_running,
    "review_negative": _f_review_negative,
    "review_missing": _f_review_missing,
    "skipped_both": _f_skipped_both,
    "task_keyword": _f_task_keyword,
    "whitespace_answer": _f_whitespace_answer,
}

_FIXED_KEYWORDS = ("固定四层", "固定路线", "全路线", "完整四层", "全四层", "all lanes")


def oracle(snap, task):
    """独立实现的契约：返回 (needs_fallback, reason)。不 import SA。"""
    needs = (not snap
             or not str(snap.get("answer") or "").strip()
             or str(snap.get("status") or "") != "done"
             or bool((snap.get("review") or {}).get("negative")))
    if any(k in str(task or "") for k in _FIXED_KEYWORDS):
        reason = "explicit_fixed_route"
    elif any(x in ("both", "all") for x in (snap.get("skipped") or [])):
        reason = "state_skipped_lanes"
    elif needs:
        reason = "state_incomplete"
    else:
        reason = ""
    return bool(needs), reason


@dataclass
class Case:
    cid: str
    tier: str
    shape: str
    fault: str
    task: str
    snap: dict = field(default_factory=dict)
    script: list = field(default_factory=list)
    dsh_state: str = "down"
    seed: int = 0


def build_routing_matrix(seeds=(1, 2, 3, 4)):
    cases = []
    for shape in SNAPSHOT_SHAPES:
        for fault in FAULTS:
            for seed in seeds:
                snap = SNAPSHOT_SHAPES[shape]
                task = TASKS["task_fixed_hint"] if shape == "task_fixed_hint" else TASKS["skipped_other"]
                snap2, task2 = FAULTS[fault](snap, task)
                cases.append(Case(
                    cid="A-%s-%s-s%d" % (shape, fault, seed), tier="A",
                    shape=shape, fault=fault, task=task2, snap=snap2, seed=seed))
    return cases


ANSWER_SCRIPTS = {
    "ok": [{"kind": "ok", "content": "这是模拟答案。"}],
    "malformed_then_ok": [{"kind": "malformed", "content": "{\"answer\": 1"},
                          {"kind": "ok", "content": "退一步的答案。"}],
    "empty_always": [{"kind": "empty", "content": ""}],
    "raise_always": [{"kind": "raise", "error": "HTTP 429 (simulated)"}],
}


def build_answer_matrix(seeds=(1, 2)):
    cases = []
    for script_name, script in ANSWER_SCRIPTS.items():
        for dsh_state in ("down", "up"):
            for seed in seeds:
                cases.append(Case(
                    cid="B-%s-%s-s%d" % (script_name, dsh_state, seed), tier="B",
                    shape="answer", fault=script_name, task="什么是道生三阶模型？",
                    script=script, dsh_state=dsh_state, seed=seed))
    return cases


def _run_routing(case: Case):
    import dgtf_super_agent.src.route_kernel as rk

    tr = Trace()
    needs = bool(rk._needs_fallback(dict(case.snap)))
    reason = rk._fixed_subroute_reason(case.task, dict(case.snap))
    tr.add("decision", needs=needs, reason=reason)
    want_needs, want_reason = oracle(case.snap, case.task)
    tr.add("oracle", needs=want_needs, reason=want_reason)
    ok = (needs == want_needs and reason == want_reason)
    return {"ok": ok, "trace": tr,
            "detail": {"needs": needs, "want_needs": want_needs,
                       "reason": reason, "want_reason": want_reason}}


def _run_answer(case: Case):
    import dgtf_super_agent.src.route_kernel as rk

    tr = Trace()
    clock = VirtualClock()
    dsh = FakeDSH(state=case.dsh_state)
    factory = LLMFactory(case.script)
    with tempfile.TemporaryDirectory(prefix="sa_sim_") as tmp:
        root = os.path.join(tmp, "root")
        os.makedirs(os.path.join(root, "docs"), exist_ok=True)
        with bind(factory, dsh, clock):
            t0 = time.perf_counter()
            err = ""
            try:
                pol = rk.AnswerPolicy(case.task, root, os.path.join(tmp, "out"),
                                      lambda e: None, provider="remote",
                                      remote_model="sim-model",
                                      remote_base_url="http://sim.invalid/v1")
                res = pol.run() or {}
            except Exception as exc:  # noqa: BLE001
                res = {}
                err = "%s: %s" % (type(exc).__name__, str(exc)[:160])
            wall_ms = (time.perf_counter() - t0) * 1000.0
    tr.add("run", err=err, status=str(res.get("status") or ""),
           answer=str(res.get("answer") or "")[:60],
           route_path=list(res.get("route_path") or []),
           llm_calls=len(factory.calls), dsh_submits=len(dsh.submits))

    status = str(res.get("status") or "")
    answer = str(res.get("answer") or "")
    ok = True
    why = []
    if err:
        ok = False
        why.append("异常：" + err)
    if not list(res.get("route_path") or []):
        ok = False
        why.append("route_path 为空")
    if case.fault == "ok":
        if status != "done" or not answer.strip():
            ok = False
            why.append("正常剧本未产出答案")
    elif case.fault == "malformed_then_ok":
        if answer.strip().startswith("{"):
            ok = False
            why.append("坏 JSON 被当作答案返回")
    elif case.fault in ("empty_always", "raise_always"):
        if answer.strip().startswith("{"):
            ok = False
            why.append("坏输入被当作答案返回")
    if dsh.submits:
        ok = False
        why.append("问答路径不该提交给 DSH")
    if case.fault == "ok" and not factory.calls:
        ok = False
        why.append("LLM 端口未被调用（绑定没生效）")
    return {"ok": ok, "trace": tr, "detail": {"why": why, "status": status,
                                              "llm_calls": len(factory.calls),
                                              "wall_ms": round(wall_ms, 1)}}


def run_case(case: Case):
    reset_sa_caches()
    fn = _run_routing if case.tier == "A" else _run_answer
    out = fn(case)
    out["cid"] = case.cid
    out["tier"] = case.tier
    out["shape"] = case.shape
    out["fault"] = case.fault
    return out
