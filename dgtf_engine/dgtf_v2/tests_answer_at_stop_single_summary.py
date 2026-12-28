# -*- coding: utf-8 -*-
"""V2.4.40 判据：停止点答案三出口共享同一 answer_summary 对象。

根因背景（V2.4.39 已兜底同步，本版消源头）：
`answer_at_stop._apply` 原写 `q["answer_summary"] = dict(asum)`，把 quality
指向新副本，而 packed["answer_summary"] 与 decision_trace["answer_summary"]
仍指旧对象；finalize 选中副本后旧对象残留 has_answer=False / no_answer=True
与过期的 answer_ready_reason（真跑 20261228_034718）。

覆盖：
  A：真实 _apply / synthesize 入口的对象同源（含 quality 旧副本重绑）
  B：版本与源码接线
  C：3 个变异体判红
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


AAS_PATH = HERE / "answer_at_stop.py"
ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.40.py"
AAS_SRC = AAS_PATH.read_text(encoding="utf-8")
ENG_SRC = ENG_PATH.read_text(encoding="utf-8")


def _load_mod(name, path, src):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(path)
    sys.modules[name] = mod
    exec(compile(src, str(path), "exec"), mod.__dict__)
    return mod


AAS = _load_mod("dgtf_v2440_aas", AAS_PATH, AAS_SRC)

CONTRACT = {"tension": "b", "residual_risk": "c", "falsifier": "d"}


def _result_linked():
    asum = {"answer": "", "stop_reason": ""}
    return {"question": "天空为什么是蓝色的？",
            "answer_summary": asum,
            "quality": {"answer_summary": asum},
            "decision_trace": {"answer_summary": asum},
            "views": {}}


def group_a():
    r = _result_linked()
    asum = r["answer_summary"]
    AAS._apply(r, "天空呈蓝色是因为瑞利散射。", "native_at_stop",
               {"tension": "a", "residual_risk": "", "falsifier": ""})
    ck("A1 _apply 后三出口仍是同一对象且正文写入",
       r["answer_summary"] is asum
       and r["quality"]["answer_summary"] is asum
       and r["decision_trace"]["answer_summary"] is asum
       and asum["answer"].startswith("天空呈蓝色"), str(asum.get("answer"))[:60])
    ck("A2 停止点契约与 answer_gates 重算留痕仍在",
       asum.get("answer_contract", {}).get("tension") == "a"
       and r["quality"].get("answer_gates_recomputed_at") == "answer_at_stop")

    # quality 原有一份独立旧副本 ⇒ 应被重绑到同一 asum
    r2 = _result_linked()
    asum2 = r2["answer_summary"]
    r2["quality"]["answer_summary"] = {"answer": "旧副本"}
    AAS._apply(r2, "新答案文本。", "native_at_stop", CONTRACT)
    ck("A3 quality 旧副本被重绑到最终 asum",
       r2["quality"]["answer_summary"] is asum2
       and asum2["answer"].startswith("新答案文本"), str(r2["quality"])[:80])

    r3 = {"question": "q", "answer_summary": {"answer": ""}, "views": {}}
    ok3 = AAS._apply(r3, "无 quality 也可写。", "native_at_stop", CONTRACT)
    ck("A4 无 quality dict 不炸", ok3 is True
       and r3["answer_summary"]["answer"].startswith("无 quality"))

    old_call, old_env = AAS._call, AAS._load_env
    AAS._load_env = lambda: None
    try:
        AAS._call = lambda *x: (
            '{"answer":"水的沸点是100摄氏度。","tension":"无",'
            '"residual_risk":"无","falsifier":"若气压变则变"}', None)
        r4 = _result_linked()
        a4 = r4["answer_summary"]
        out4 = AAS.synthesize(r4)
        ck("A5 synthesize 真实入口后三出口仍同源",
           out4.get("ok") and r4["answer_summary"] is a4
           and r4["quality"]["answer_summary"] is a4
           and r4["decision_trace"]["answer_summary"] is a4
           and "100摄氏度" in a4["answer"], str(out4)[:100])
    finally:
        AAS._call, AAS._load_env = old_call, old_env


def group_b():
    ck("B1 版本两处 = 2.4.40",
       "Meta-DGTF-道生三阶模型 · V2.4.40" in ENG_SRC
       and '__version__ = "2.4.40"' in ENG_SRC)
    ck("B2 源码不再 dict(asum) 复制 quality summary",
       'q["answer_summary"] = asum' in AAS_SRC
       and 'q["answer_summary"] = dict(asum)' not in AAS_SRC)


def group_c():
    m1 = _load_mod("dgtf_v2440_m1", AAS_PATH, AAS_SRC.replace(
        'q["answer_summary"] = asum', 'q["answer_summary"] = dict(asum)', 1))
    r1 = _result_linked()
    m1._apply(r1, "答案。", "native_at_stop", CONTRACT)
    ck("C1 变异体：恢复 dict 复制 ⇒ 三出口不同对象（判红）",
       r1["quality"]["answer_summary"] is not r1["answer_summary"])

    m2 = _load_mod("dgtf_v2440_m2", AAS_PATH, AAS_SRC.replace(
        'q["answer_summary"] = asum', 'q["answer_summary"] = {}', 1))
    r2 = _result_linked()
    m2._apply(r2, "答案。", "native_at_stop", CONTRACT)
    ck("C2 变异体：quality 指向空 dict ⇒ 同步丢失（判红）",
       r2["quality"]["answer_summary"] == {})

    m3 = _load_mod("dgtf_v2440_m3", AAS_PATH, AAS_SRC.replace(
        '        q["answer_summary"] = asum\n        # ★ [Round 161]',
        '        # ★ [Round 161]', 1))
    r3 = _result_linked()
    r3["quality"]["answer_summary"] = {"answer": ""}
    m3._apply(r3, "停止点答案。", "native_at_stop", CONTRACT)
    ck("C3 变异体：不更新 quality summary ⇒ 旧副本仍空（判红）",
       r3["quality"]["answer_summary"].get("answer") == "")


if __name__ == "__main__":
    group_a()
    group_b()
    group_c()
    print("%d / %d" % (len(P), len(F)))
    print("PASS" if not F else "FAIL: " + ", ".join(F))
    raise SystemExit(0 if not F else 1)
