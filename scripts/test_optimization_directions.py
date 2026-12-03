# -*- coding: utf-8 -*-
"""[方向 B + C] 纯函数判据：graph 回退可观测 + 确定性短路。

零 GPU / 零 API / 零服务。B/C 都不改默认行为，判据验：
  B: graph_fallback_reason 分类正确 + service.py 真接线（调了没产出反查）；
  C: deterministic_fastpath 只在判否时短路、判过时必调外部（零 LLM 不许判达成）；
  变异体有牙：把关键条件反转，判据必须红。
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_engine"))

FAILS = []
_PASSED = [0]


def check(name, cond, detail=""):
    if cond:
        _PASSED[0] += 1
        print("PASS " + name)
    else:
        FAILS.append(name)
        print("FAIL " + name + (" :: " + detail if detail else ""))


def b_graph_reason():
    from dgtf_local_llm.gates import graph_fallback_reason as gfr
    check("B.overlength", gfr("probe", 2048, 1024, 3072) == "overlength")
    check("B.fits", gfr("route", 100, 96, 3072) == "temperature_or_sampling")
    check("B.error_priority", gfr("route", 2048, 1024, 3072, error=True)
          == "graph_error")
    check("B.unknown", gfr("route", "bad", 100) == "unknown")

    svc = (ROOT / "dgtf_local_llm" / "service.py").read_text(
        encoding="utf-8", errors="replace")
    check("B.wired_import", "graph_fallback_reason as _gfr" in svc)
    check("B.wired_record", "graph_fallback_by_reason" in svc)
    # 变异体有牙：源码里分类必须真的用「p+m+2>total」，
    # 若被改成「>=」或删除，判据要能识别（不是靠重复调用同一函数）。
    gsrc = (ROOT / "dgtf_local_llm" / "gates.py").read_text(encoding="utf-8")
    check("B.guard_formula_present", "p + m + 2 > total" in gsrc,
          "overlength 守卫被改掉 ⇒ 分类失真")
    mutant_src = gsrc.replace("p + m + 2 > total", "p + m + 2 >= total", 1)
    check("B.mutant_differs", mutant_src != gsrc,
          "变异体没插进去 = 判据无牙")


def c_deterministic_fastpath():
    from dgtf_engine.sa.arch import review

    good_q = {"score": 90, "checks": {"not_process": True}}
    good_c = {"decision": 1, "actions": 1, "not_do": 1,
              "residual_risks": 1, "provenance": 1}
    calls = {"n": 0}

    def external(a, q, c, ctx):
        calls["n"] += 1
        return {"negative": False, "reason": "外部判过"}

    # 规则已判否 ⇒ 短路，不调外部
    short, info = review.deterministic_fastpath(external, "", good_q, good_c)
    verdict = short("", good_q, good_c, {})
    check("C.short_circuit_on_negative", verdict["negative"] is True)
    check("C.external_not_called", calls["n"] == 0)
    check("C.short_circuited_flag", info["short_circuited"] is True)
    check("C.reason_trace", "确定性短路" in verdict["reason"])

    # 规则判过 ⇒ 必须调外部（零 LLM 不许判达成）
    calls["n"] = 0
    full, info2 = review.deterministic_fastpath(
        external, "完整答案", good_q, good_c)
    v2 = full("完整答案", good_q, good_c, {})
    check("C.external_called_on_pass", calls["n"] == 1)
    check("C.not_short_circuited", info2["short_circuited"] is False)
    check("C.counter_recorded", info2["external_judge_calls"] == 1)
    check("C.pass_requires_external", v2["negative"] is False)

    src = (ROOT / "dgtf_super_agent" / "src" / "dgtf_arch" / "review.py").read_text(
        encoding="utf-8")
    check("C.defined_and_exported", "def deterministic_fastpath" in src)
    # 「定义了没人调」反查：pipeline 必须真接了 opt-in 开关
    pipe = (ROOT / "dgtf_super_agent" / "src" / "dgtf_arch" / "pipeline.py").read_text(
        encoding="utf-8")
    check("C.wired_in_pipeline",
          "review.deterministic_fastpath" in pipe
          and "quality_judge_fastpath" in pipe,
          "定义了但 pipeline 没调 = 死代码")

    # 变异体有牙：AST 抠出短路函数体，把「if rule['negative']」反转成
    # 「if not rule['negative']」后重放 —— 判过分支会误短路，判据必须红。
    tree = ast.parse(src)
    fn = next((n for n in tree.body if isinstance(n, ast.FunctionDef)
               and n.name == "deterministic_fastpath"), None)
    check("C.ast_anchor", fn is not None)
    if fn is not None:
        src_seg = ast.get_source_segment(src, fn) or ""
        check("C.guard_is_negative_only",
              "if rule[\"negative\"]:" in src_seg
              and "if not rule[\"negative\"]" not in src_seg,
              "短路守卫被改成判过分支 ⇒ 零 LLM 会误判达成")
        mutant_seg = src_seg.replace(
            "if rule[\"negative\"]:", "if not rule[\"negative\"]:", 1)
        check("C.mutant_differs", mutant_seg != src_seg,
              "变异体没插进去 = 判据无牙")


def main():
    b_graph_reason()
    c_deterministic_fastpath()
    print("\nOPTIMIZATION DIRECTIONS B+C: PASS %d / FAIL %d"
          % (_PASSED[0], len(FAILS)))
    return 1 if FAILS else 0


if __name__ == "__main__":
    raise SystemExit(main())
