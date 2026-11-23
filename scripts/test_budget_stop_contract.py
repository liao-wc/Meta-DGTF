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

RAW = 45000
EFF = 38250
USED = 41414
RESERVE = 6750          # 15% of 45k, above the 4k floor
OPS_STOP = EFF - RESERVE  # 31500

DIRTY = ("【整体命题】__BUDGET_STOP__\n\n__BUDGET_STOP__\n\n"
         "【整合后的回答（二次修复）】\n__BUDGET_STOP__")


def _load_engine():
    spec = importlib.util.spec_from_file_location(
        "meta_dgtf_budget_contract", ENGINE)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod


def _packed():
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
        "budget": {"raw_max_tokens": RAW, "effective_stop": EFF,
                   "used_tokens": USED, "hard_hit": True,
                   "stop_reason": "hard_budget_exhausted",
                   "stop_stage": "contract_repair"},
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

    # 1) budget gate: ops stops at 31500, answer stage may use 41414, raw is hard.
    ck(mod.budget_gate("self_check", OPS_STOP - 1, EFF, RESERVE, RAW) ==
       (True, "ops"), "gate.ops_below_reserve_line")
    ck(mod.budget_gate("self_check", OPS_STOP, EFF, RESERVE, RAW) ==
       (False, "ops_budget_reserved"), "gate.ops_stops_at_reserve_line")
    ck(mod.budget_gate("eval", USED, EFF, RESERVE, RAW) ==
       (False, "ops_budget_reserved"), "gate.eval_blocked_after_ops_stop")
    ck(mod.budget_gate("answer_assembly", OPS_STOP, EFF, RESERVE, RAW) ==
       (True, "answer_reserve"), "gate.answer_allowed_past_ops_stop")
    ck(mod.budget_gate("contract_repair", USED, EFF, RESERVE, RAW) ==
       (True, "answer_reserve"), "gate.contract_repair_uses_reserve")
    ck(mod.budget_gate("thesis_repair", USED, EFF, RESERVE, RAW) ==
       (True, "answer_reserve"), "gate.thesis_repair_uses_reserve")
    ck(mod.budget_gate("answer_assembly", RAW, EFF, RESERVE, RAW) ==
       (False, "hard_budget_exhausted"), "gate.answer_hard_stop_at_raw")
    ck(mod.budget_gate("answer_assembly", 0, 0, 0, 0) ==
       (True, "unlimited"), "gate.unlimited_when_no_budget")

    # 2) sentinel scrub: header-only shells must not survive as answer text.
    clean, hit = mod._strip_budget_stop(DIRTY)
    ck(hit and clean == "", "sentinel.replay_text_fully_scrubbed")
    clean, hit = mod._strip_budget_stop("第一句 __BUDGET_STOP__ 第二句")
    ck(hit and "__BUDGET_STOP__" not in clean and "第一句" in clean
       and "第二句" in clean, "sentinel.inline_text_kept_without_marker")
    clean, hit = mod._strip_budget_stop("正常答案")
    ck((not hit) and clean == "正常答案", "sentinel.clean_text_untouched")

    # 3) single source of truth: answer / has_answer / answer_ready / stop_reason.
    packed = _packed()
    mod.sanitize_answer_summary(packed, "")
    mod.finalize_answer_flags(packed, "")
    asum = packed.get("answer_summary") or {}
    q = packed.get("quality") or {}
    dt = packed.get("decision_trace") or {}
    ck("__BUDGET_STOP__" not in str(asum.get("answer") or ""),
       "flags.answer_has_no_sentinel")
    ck(asum.get("has_answer") is False, "flags.answer_summary.has_answer_false")
    ck(asum.get("no_answer") is True, "flags.answer_summary.no_answer_true")
    ck(asum.get("answer_ready") is False, "flags.answer_summary.ready_false")
    ck(packed.get("has_answer") is False, "flags.packed.has_answer_false")
    ck(packed.get("no_answer") is True, "flags.packed.no_answer_true")
    ck(q.get("answer_ready") is False, "flags.quality.ready_false")
    ck(dt.get("answer_ready") is False, "flags.decision_trace.ready_false")
    ck(asum.get("budget_stop_detected") is True,
       "flags.budget_stop_detected")
    stop = str(asum.get("stop_reason") or "")
    ck("预算截断" in stop, "flags.stop_reason_is_budget_cut")
    ck(str(USED) in stop and str(EFF) in stop and str(RAW) in stop,
       "flags.stop_reason_carries_budget_trace")
    ck(q.get("answer_summary") is asum,
       "flags.quality_points_to_same_summary")

    # 4) source wiring: gate must live in LLM.call, reserve must keep >=4k.
    src = ENGINE.read_text(encoding="utf-8")
    ck("_allowed, _gate_code = budget_gate(" in src, "wiring.budget_gate_in_call")
    ck('if not _allowed:' in src and "return BUDGET_STOP_SENTINEL" in src,
       "wiring.sentinel_on_denied_call")
    ck("max(4000, int(_raw_budget * 0.15))" in src,
       "wiring.answer_reserve_has_4k_floor")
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

    print("TOTAL %d PASS / 0 FAIL budget reserve + sentinel exit contract"
          % checks)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
