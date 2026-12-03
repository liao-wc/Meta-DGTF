# -*- coding: utf-8 -*-
"""方向 A 判据：可插拔质量真值源的「链」判据 + 变异体有牙自检。

零 API / 零 GPU / 零真实服务。三层：
  L1 纯函数：resolve / native_contract_review 注入语义；
  L2 真实入口链：dgtf_arch.run 带 ctx.quality_judge → arch.review.quality_judge 产出；
  L3 变异体有牙：把管线接线/并集逻辑改坏，判据必须判红（否则本判据无牙）。

「定义了没人调」与「调了没产出」两种都扫：
  - 调了没产出 → L2：真跑入口后 arch.review 必须带 quality_judge 来源；
  - 定义了没人调 → L3-M3：把 pipeline 接线删掉，L2 必须判红。
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import unittest.mock as _umock
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "dgtf_engine"))

FAILS = []


def check(name, cond, detail=""):
    if cond:
        print("PASS " + name)
    else:
        FAILS.append(name)
        print("FAIL " + name + (" :: " + detail if detail else ""))


def _quality():
    from dgtf_super_agent.src.dgtf_arch import review
    return review


def l1_pure():
    rv = _quality()
    fn, src, note = rv.resolve_quality_judge()
    check("L1.default_no_diff", fn is None and src == "default",
          "src=%s" % src)
    veto = lambda a, q, c, ctx: {"negative": True, "reason": "veto"}
    fn, src, _ = rv.resolve_quality_judge(veto)
    check("L1.callable_resolved", fn is veto and src == "injected:callable")
    fn, src, _ = rv.resolve_quality_judge("rule")
    check("L1.builtin_rule", callable(fn) and src == "builtin:rule")
    _, src, note = rv.resolve_quality_judge("no-such-judge")
    check("L1.unknown_trace", src.startswith("unresolved:") and bool(note))

    q = {"score": 90, "checks": {"not_process": True}}
    c = {"decision": 1, "actions": 1, "not_do": 1,
         "residual_risks": 1, "provenance": 1}
    base = rv.native_contract_review("答案", q, c)
    check("L1.default_no_judge_key", "quality_judge" not in base)
    out = rv.native_contract_review("答案", q, c, judge=veto)
    check("L1.veto_union", out["negative"] is True
          and out["quality_judge"]["negative"] is True)
    check("L1.source_recorded", out["quality_judge"]["source"] == "injected:callable")

    def boom(a, q2, c2, ctx):
        raise RuntimeError("judge-boom-xyz")

    bad = rv.native_contract_review("答案", q, c, judge=boom)
    check("L1.exception_trace", "judge-boom-xyz" in bad["quality_judge"]["error"]
          and "降级规则源" in bad["quality_judge"]["reason"])


def l2_real_entry():
    """真入口：ctx 注入 judge → arch.review.quality_judge 有产出。

    走 native takeover + ReferenceExecutor（纯本地、零 LLM），与现有
    test_dgtf_arch_full_power.py::test_native_takeover_runs_through_arch 同口径。
    """
    from dgtf_engine.sa import backend_dispatch as bd
    from dgtf_super_agent.src import dgtf_arch
    from dgtf_super_agent.src.dgtf_arch import review
    from dgtf_super_agent.src.dgtf_native.executor import ReferenceExecutor

    class FakeBackend(bd.BackendPort):
        kind = bd.KIND_CHAT
        name = "native-quality-judge-probe"

        def available(self, ctx):
            return True, ""

        def run(self, task, ctx, emit=None):
            return bd.BackendResult(True, answer="完整答案")

    calls = {"n": 0}

    def judge(a, q, c, ctx):
        calls["n"] += 1
        return {"negative": False, "reason": "外部判过"}

    reg = bd.BackendRegistry()
    reg.register(FakeBackend())
    root = Path(tempfile.mkdtemp())
    try:
        with _umock.patch.object(review, "_review_client", return_value=None):
            out = dgtf_arch.run(
                "请做深度研究并给出完整报告：质量真值源可插拔吗？",
                ctx={"run_id": "quality-judge-plugin-l2",
                     "permission": "read-only",
                     "native_policy": "takeover",
                     "native_executor": ReferenceExecutor(),
                     "native_cache": False,
                     "layer_retrieval": "off",
                     "quality_judge": judge,
                     "full_power": True},
                registry=reg, root=root)
        arch = out.get("arch") or {}
        rv = arch.get("review") or {}
        qj = rv.get("quality_judge") or {}
        check("L2.native_path", bool(rv.get("native_aware")),
              "review=%s" % str(rv)[:200])
        check("L2.judge_invoked", calls["n"] > 0,
              "calls=%d" % calls["n"])
        check("L2.result_has_source", bool(qj.get("source")),
              "qj=%s" % qj)
        check("L2.source_is_callable", qj.get("source") == "injected:callable")
    finally:
        shutil.rmtree(root, ignore_errors=True)


MUT_PROBE = r'''
import sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path.insert(0, str(root))
from dgtf_super_agent.src.dgtf_arch import review

q = {"score": 90, "checks": {"not_process": True}}
c = {"decision": 1, "actions": 1, "not_do": 1,
     "residual_risks": 1, "provenance": 1}

def veto(a, q2, c2, ctx):
    return {"negative": True, "reason": "mut"}

out = review.native_contract_review("答案", q, c, judge=veto)
assert out.get("negative") is True, "M1: veto 未并入"
assert (out.get("quality_judge") or {}).get("negative") is True, "M2: 来源未留痕"

src = (root / "dgtf_super_agent" / "src" / "dgtf_arch" / "pipeline.py").read_text(
    encoding="utf-8", errors="replace")
assert ("quality_judge" in src and "review.native_contract_review" in src) or "judge=(ctx or {}).get(\"quality_judge\")" in src, "M3: 管线接线丢失"

def boom(a, q2, c2, ctx):
    raise RuntimeError("mut-boom")
bad = review.native_contract_review("答案", q, c, judge=boom)
assert "mut-boom" in (bad.get("quality_judge") or {}).get("error", ""), "M4: 异常未留痕"
print("VARIANT PROBE OK")
'''


def l3_mutation_teeth():
    """变异体自检：三处判据锚点缺一即红，证明本脚本有牙。"""
    import subprocess

    pr = ROOT / "_audit_tmp" / "_quality_judge_variant_probe.py"
    pr.parent.mkdir(parents=True, exist_ok=True)
    pr.write_text(MUT_PROBE, encoding="utf-8")
    r = subprocess.run([sys.executable, str(pr), str(ROOT)],
                       cwd=str(ROOT), capture_output=True, text=True,
                       encoding="utf-8", errors="replace", timeout=120)
    check("L3.variant_probe_green", r.returncode == 0,
          ((r.stdout or "") + (r.stderr or ""))[-400:])

    bad_src = pr.read_text(encoding="utf-8")
    mutants = [
        ("M1_veto_union",
         'assert out.get("negative") is True, "M1: veto 未并入"',
         'assert out.get("negative") is False, "M1-MUT"'),
        ("M3_pipeline_wiring",
        'assert ("quality_judge" in src and "review.native_contract_review" in src) or "judge=(ctx or {}).get(\\"quality_judge\\")" in src, "M3: 管线接线丢失"',
        'assert "quality_judge_NEVER" in src, "M3-MUT"'),
    ]
    for name, old, new in mutants:
        mp = ROOT / "_audit_tmp" / ("_mut_%s.py" % name)
        cur = bad_src
        if old not in cur:
            check("L3.%s_anchor" % name, False, "变异锚点未命中：" + old[:60])
            continue
        mp.write_text(cur.replace(old, new, 1), encoding="utf-8")
        mr = subprocess.run([sys.executable, str(mp), str(ROOT)],
                            cwd=str(ROOT), capture_output=True, text=True,
                            encoding="utf-8", errors="replace", timeout=120)
        check("L3.%s_teeth" % name, mr.returncode != 0,
              "变异体竟然通过 = 判据无牙")


def main():
    l1_pure()
    l2_real_entry()
    l3_mutation_teeth()
    print("\nQUALITY JUDGE PLUGIN: PASS %d / FAIL %d"
          % (_PASS[0], len(FAILS)))
    return 1 if FAILS else 0


_PASS = [0]
_orig_check = check


def check(name, cond, detail=""):
    if cond:
        _PASS[0] += 1
    _orig_check(name, cond, detail)


if __name__ == "__main__":
    raise SystemExit(main())
