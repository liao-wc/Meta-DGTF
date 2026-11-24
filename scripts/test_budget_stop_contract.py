# -*- coding: utf-8 -*-
"""Budget reserve + sentinel contract regression.

Replays outputs/patrol_20261119_psych.packed.json:
    raw=45000 / effective_stop=38250 / used=41414 / hard_hit=true
The old engine returned "__BUDGET_STOP__" as answer text. This test pins:
  1. ops/eval stops before the answer reserve line;
  2. answer assembly/repair still gets one chance up to raw;
  3. the sentinel never reaches answer text or answer_summary;
  4. has_answer/no_answer/answer_ready and stop_reason stay traceable.
"""
from __future__ import annotations

import importlib.util
import json
import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENGINE = ROOT / "dgtf_engine" / "dgtf_v2" / "engine" / "Meta-DGTF-V2.4.1.py"
REPLAY = ROOT / "outputs" / "patrol_20261119_psych.packed.json"
sys.path.insert(0, str(ROOT / "dgtf_engine"))

# The engine calls load_dotenv() at import time. Keep this test away from .env:
# a no-op dotenv module makes that call harmless without reading credentials.
_fake_dotenv = types.ModuleType("dotenv")
_fake_dotenv.load_dotenv = lambda *args, **kwargs: None
_fake_dotenv.find_dotenv = lambda *args, **kwargs: ""
_fake_dotenv.dotenv_values = lambda *args, **kwargs: {}
sys.modules["dotenv"] = _fake_dotenv

# 两档预算对照：45k 是线上回放档，90k 是长任务档。
# engine 口径（Meta-DGTF-V2.4.1.py）：
#   effective_stop = raw - min(60000, raw*15%)
#   answer_reserve = min(max(4000, raw*15%), max(1, raw*40%))
#   ops_stop = effective_stop - answer_reserve
SCENARIOS = (
    {"name": "45k", "raw": 45000, "eff": 38250, "used": 41414,
     "reserve": 6750, "ops_stop": 31500, "ample_used": 30000,
     "hard_hit": True, "stop_reason": "hard_budget_exhausted"},
    {"name": "90k", "raw": 90000, "eff": 76500, "used": 70000,
     "reserve": 13500, "ops_stop": 63000, "ample_used": 50000,
     "hard_hit": False, "stop_reason": ""},
)
# 回放包固定是 45k 档，正文哨兵/flag 断言按该档取证；90k 用内联固定快照。

DIRTY = ("【整体命题】__BUDGET_STOP__\n\n__BUDGET_STOP__\n\n"
         "【整合后的回答（二次修复）】\n__BUDGET_STOP__")
# 90k 充足预算档的固定正文：不含哨兵，必须原样保留。
AMPLE_ANSWER = "90k 充足预算：答案正常生成，正文不含哨兵。"


def _load_engine():
    spec = importlib.util.spec_from_file_location(
        "meta_dgtf_budget_contract", ENGINE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _packed(sc=None):
    """固定 packed 快照（不读磁盘，避免输出目录变化导致脆断）。"""
    sc = sc or SCENARIOS[0]
    asum = {
        "question_type": "boundary",
        "answer": DIRTY,
        "answer_ready": False,
        "raw_answer_ready": False,
        "answer_quality": "unverified",
        "stop_reason": "",
        "answer_ready_reason": "未就绪：过程合同=未通过",
    }
    return {
        "question": "社交媒体与短视频使用对青少年心理健康的影响："
                    "2026年的研究证据支持哪些因果结论？",
        "answer_summary": asum,
        "quality": {"answer_summary": asum, "answer_ready": False,
                    "answer_status": "no_answer"},
        "decision_trace": {"answer_ready": False},
        "budget": {"raw_max_tokens": sc["raw"], "effective_stop": sc["eff"],
                   "used_tokens": sc["used"], "hard_hit": bool(sc["hard_hit"]),
                   "stop_reason": sc["stop_reason"],
                   "stop_stage": "contract_repair"},
    }


def _packed_ample():
    """固定 90k 充足预算快照：used 远低于 ops_stop，正文已生成且无哨兵。

    与 45k 回放快照一样内联写死，不读 outputs/，避免输出目录变化导致脆断。
    """
    sc = SCENARIOS[1]
    asum = {
        "question_type": "boundary",
        "answer": AMPLE_ANSWER,
        "answer_ready": True,
        "raw_answer_ready": True,
        "answer_quality": "verified",
        "stop_reason": "",
        "answer_ready_reason": "就绪：过程合同通过",
        "answer_status": "ok",
    }
    return {
        "question": "社交媒体与短视频使用对青少年心理健康的影响："
                    "2026年的研究证据支持哪些因果结论？",
        "answer_summary": asum,
        "quality": {"answer_summary": asum, "answer_ready": True,
                    "answer_status": "ok"},
        "decision_trace": {"answer_ready": True},
        "budget": {"raw_max_tokens": sc["raw"], "effective_stop": sc["eff"],
                   "used_tokens": sc["ample_used"], "hard_hit": False,
                   "stop_reason": "", "stop_stage": ""},
    }


def main() -> int:
    mod = _load_engine()
    checks = 0

    def ck(cond, name):
        nonlocal checks
        checks += 1
        print(("PASS " if cond else "FAIL ") + name)
        if not cond:
            raise AssertionError(name)

    # 1) budget gate: 两档都必须在 ops_stop 停、答案段可越线、raw 硬停。
    ck(mod.budget_gate("answer_assembly", 0, 0, 0, 0) ==
       (True, "unlimited"), "gate.unlimited_when_no_budget")
    for sc in SCENARIOS:
        raw, eff = sc["raw"], sc["eff"]
        used, reserve = sc["used"], sc["reserve"]
        ops_stop, name = sc["ops_stop"], sc["name"]
        # 公式固化：90k 档 reserve=13.5k、ops_stop=63k 不是手写巧合。
        ck(eff == raw - min(60000, int(raw * 0.15)),
           "%s.formula.effective_stop" % name)
        ck(reserve == min(max(4000, int(raw * 0.15)),
                          max(1, int(raw * 0.4))),
           "%s.formula.answer_reserve" % name)
        ck(ops_stop == eff - reserve, "%s.formula.ops_stop" % name)
        ck(mod.budget_gate("self_check", ops_stop - 1, eff, reserve, raw) ==
           (True, "ops"), "%s.gate.ops_below_reserve_line" % name)
        ck(mod.budget_gate("self_check", sc["ample_used"], eff, reserve, raw) ==
           (True, "ops"), "%s.gate.ops_not_stopped_with_ample_budget" % name)
        ck(mod.budget_gate("eval", sc["ample_used"], eff, reserve, raw) ==
           (True, "ops"), "%s.gate.eval_not_stopped_with_ample_budget" % name)
        ck(mod.budget_gate("self_check", ops_stop, eff, reserve, raw) ==
           (False, "ops_budget_reserved"),
           "%s.gate.ops_stops_at_reserve_line" % name)
        ck(mod.budget_gate("eval", used, eff, reserve, raw) ==
           (False, "ops_budget_reserved"),
           "%s.gate.eval_blocked_after_ops_stop" % name)
        ck(mod.budget_gate("answer_assembly", ops_stop, eff, reserve, raw) ==
           (True, "answer_reserve"),
           "%s.gate.answer_allowed_past_ops_stop" % name)
        ck(mod.budget_gate("answer_assembly", used, eff, reserve, raw) ==
           (True, "answer_reserve"),
           "%s.gate.answer_not_stopped_inside_reserve" % name)
        ck(mod.budget_gate("contract_repair", used, eff, reserve, raw) ==
           (True, "answer_reserve"),
           "%s.gate.contract_repair_uses_reserve" % name)
        ck(mod.budget_gate("thesis_repair", used, eff, reserve, raw) ==
           (True, "answer_reserve"),
           "%s.gate.thesis_repair_uses_reserve" % name)
        ck(mod.budget_gate("answer_assembly", raw, eff, reserve, raw) ==
           (False, "hard_budget_exhausted"),
           "%s.gate.answer_hard_stop_at_raw" % name)

    # 2) sentinel scrub: header-only shells must not survive as answer text.
    clean, hit = mod._strip_budget_stop(DIRTY)
    ck(hit and clean == "", "sentinel.replay_text_fully_scrubbed")
    clean, hit = mod._strip_budget_stop("第一句 __BUDGET_STOP__ 第二句")
    ck(hit and "__BUDGET_STOP__" not in clean and "第一句" in clean
       and "第二句" in clean, "sentinel.inline_text_kept_without_marker")
    clean, hit = mod._strip_budget_stop("正常答案")
    ck((not hit) and clean == "正常答案", "sentinel.clean_text_untouched")

    # 3) single source of truth: answer / has_answer / answer_ready / stop_reason.
    #    45k 回放档 + 90k 充足预算档各用一份固定 packed 快照；90k 的 used 已过
    #    ops 预留线但未到 raw，正好覆盖「答案段仍有一次机会」且不得误报硬停。
    for sc in SCENARIOS:
        name = sc["name"]
        packed = _packed(sc)
        mod.sanitize_answer_summary(packed, "")
        mod.finalize_answer_flags(packed, "")
        asum = packed.get("answer_summary") or {}
        q = packed.get("quality") or {}
        dt = packed.get("decision_trace") or {}
        ck("__BUDGET_STOP__" not in str(asum.get("answer") or ""),
           "%s.flags.answer_has_no_sentinel" % name)
        ck(asum.get("has_answer") is False,
           "%s.flags.answer_summary.has_answer_false" % name)
        ck(asum.get("no_answer") is True,
           "%s.flags.answer_summary.no_answer_true" % name)
        ck(asum.get("answer_ready") is False,
           "%s.flags.answer_summary.ready_false" % name)
        ck(packed.get("has_answer") is False,
           "%s.flags.packed.has_answer_false" % name)
        ck(packed.get("no_answer") is True,
           "%s.flags.packed.no_answer_true" % name)
        ck(q.get("answer_ready") is False,
           "%s.flags.quality.ready_false" % name)
        ck(dt.get("answer_ready") is False,
           "%s.flags.decision_trace.ready_false" % name)
        ck(asum.get("budget_stop_detected") is True,
           "%s.flags.budget_stop_detected" % name)
        stop = str(asum.get("stop_reason") or "")
        ck("预算截断" in stop, "%s.flags.stop_reason_is_budget_cut" % name)
        ck(str(sc["used"]) in stop and str(sc["eff"]) in stop
           and str(sc["raw"]) in stop,
           "%s.flags.stop_reason_carries_budget_trace" % name)
        ck(q.get("answer_summary") is asum,
           "%s.flags.quality_points_to_same_summary" % name)
        # 同源：quality / decision_trace / answer_summary 的 ready 原因一致。
        ck(q.get("answer_ready_reason") == asum.get("answer_ready_reason")
           and dt.get("answer_ready_reason") == asum.get("answer_ready_reason"),
           "%s.flags.ready_reason_same_source" % name)

    # 3b) 90k 充足预算：不得误停，哨兵不得进正文，answer_ready 三出口同源。
    ample = _packed_ample()
    mod.sanitize_answer_summary(ample, "")
    mod.finalize_answer_flags(ample, "")
    aas = ample.get("answer_summary") or {}
    aq = ample.get("quality") or {}
    adt = ample.get("decision_trace") or {}
    ck(aas.get("answer") == AMPLE_ANSWER,
       "90k_ample.flags.answer_kept_without_change")
    ck("__BUDGET_STOP__" not in str(aas.get("answer") or ""),
       "90k_ample.flags.answer_has_no_sentinel")
    ck(aas.get("has_answer") is True, "90k_ample.flags.has_answer_true")
    ck(aas.get("no_answer") is False, "90k_ample.flags.no_answer_false")
    ck(aas.get("answer_ready") is True,
       "90k_ample.flags.answer_summary.ready_true")
    ck(ample.get("has_answer") is True, "90k_ample.flags.packed.has_answer_true")
    ck(ample.get("no_answer") is False, "90k_ample.flags.packed.no_answer_false")
    ck(aq.get("answer_ready") is True, "90k_ample.flags.quality.ready_true")
    ck(adt.get("answer_ready") is True,
       "90k_ample.flags.decision_trace.ready_true")
    ck(aas.get("budget_stop_detected") is not True,
       "90k_ample.flags.no_false_budget_stop_flag")
    ck("预算截断" not in str(aas.get("stop_reason") or ""),
       "90k_ample.flags.stop_reason_not_budget_cut")
    ck(aq.get("answer_summary") is aas,
       "90k_ample.flags.quality_points_to_same_summary")
    ck(aq.get("answer_ready") is adt.get("answer_ready") is True,
       "90k_ample.flags.ready_same_source_true")

    # 4) source wiring: gate must live in LLM.call, reserve must keep >=4k.
    src = ENGINE.read_text(encoding="utf-8")
    ck("_allowed, _gate_code = budget_gate(" in src, "wiring.budget_gate_in_call")
    ck('if not _allowed:' in src and "return BUDGET_STOP_SENTINEL" in src,
       "wiring.sentinel_on_denied_call")
    ck("max(4000, int(_raw_budget * 0.15))" in src,
       "wiring.answer_reserve_has_4k_floor")
    ck("min(60000, int(_raw_budget * 0.15))" in src,
       "wiring.effective_stop_reserve_capped_60k")
    ck("max(1, int(_raw_budget * 0.4))" in src,
       "wiring.answer_reserve_capped_at_40pct")
    ck('stage="answer_assembly"' in src, "wiring.answer_assembly_stage_wired")
    ck("sanitize_answer_summary(result, _bs_reason0)" in src and
       "finalize_answer_flags(result, _bs_reason0)" in src,
       "wiring.export_gate_scrubs_sentinel")

    # 5) real replay artifact (if present): no sentinel may remain as answer.
    if REPLAY.is_file():
        d = json.loads(REPLAY.read_text(encoding="utf-8"))
        usage = d.get("usage") if isinstance(d.get("usage"), dict) else {}
        if isinstance(usage.get("budget"), dict):
            d["budget"] = dict(usage["budget"])
        mod.sanitize_answer_summary(d, "")
        mod.finalize_answer_flags(d, "")
        ras = d.get("answer_summary") or {}
        ck("__BUDGET_STOP__" not in str(ras.get("answer") or ""),
           "replay.answer_has_no_sentinel")
        ck(ras.get("has_answer") is False, "replay.has_answer_false")
        ck(ras.get("answer_ready") is False, "replay.answer_ready_false")
        ck("预算截断" in str(ras.get("stop_reason") or ""),
           "replay.stop_reason_traceable")
    else:
        print("SKIP replay artifact missing: %s" % REPLAY.name)

    print("TOTAL %d PASS / 0 FAIL budget reserve + sentinel exit contract "
          "(45k/90k)" % checks)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
