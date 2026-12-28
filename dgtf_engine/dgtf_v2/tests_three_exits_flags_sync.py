# -*- coding: utf-8 -*-
"""V2.4.39 判据：decision_trace.answer_summary 副本的 flags 与最终三出口同步。

真跑证据（V2.4.30 packed）：
- 20261228_040355_水的沸点是多少摄氏度.packed.json：
  answer_summary.has_answer=True / no_answer=False，正文 155 字；
  decision_trace.answer_summary 却 has_answer=False / no_answer=True；
- 20261228_034718 同样（正文 681 字 vs dt 副本 no_answer=True）。
根因：answer_at_stop 把 quality.answer_summary 写成 dict(asum) 副本，
finalize 选中副本后 decision_trace 里的旧对象无人同步。

覆盖：
  A：真实 finalize_answer_flags（两分支同步 / 无副本不误改 / 不炸）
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


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.39.py"
ENG_SRC = ENG_PATH.read_text(encoding="utf-8")


def _load_engine(name, src=None):
    src = src if src is not None else ENG_SRC
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG = _load_engine("dgtf_v2439_eng")


def _scenario(answer, dt_flags):
    asum = {"answer": answer, "has_answer": False, "no_answer": True}
    dt_asum = {"answer": answer, "has_answer": dt_flags[0],
               "no_answer": dt_flags[1]}
    pk = {"budget": {"raw_max_tokens": 2000000, "effective_stop": 1940000,
                     "used_tokens": 21947, "hard_hit": False,
                     "ops_stop_hit": False, "stop_reason": ""},
          "answer_summary": asum,
          "quality": {"answer_summary": asum},
          "decision_trace": {"answer_summary": dt_asum,
                             "answer_ready": False}}
    return pk


def group_a():
    p = _scenario("在标准大气压下纯水的沸点是100摄氏度。", (False, True))
    ENG.finalize_answer_flags(p)
    dt_asum = p["decision_trace"]["answer_summary"]
    ck("A1 有正文分支：dt 副本 flags 同步为 True/False",
       p["has_answer"] is True and p["no_answer"] is False
       and dt_asum["has_answer"] is True and dt_asum["no_answer"] is False,
       str(dt_asum))
    ck("A2 dt 副本 content 与最终 answer_summary 一致",
       dt_asum["answer"] == p["answer_summary"]["answer"])

    p2 = _scenario("", (True, False))
    ENG.finalize_answer_flags(p2)
    dt2 = p2["decision_trace"]["answer_summary"]
    ck("A3 无答案分支：dt 副本同步为 False/True",
       p2["has_answer"] is False and dt2["has_answer"] is False
       and dt2["no_answer"] is True, str(dt2))

    # 同一对象（无副本）：不重建、不改引用
    asum = {"answer": "100摄氏度", "has_answer": False, "no_answer": True}
    same_dt = {"answer_summary": asum, "answer_ready": False}
    p3 = {"budget": p["budget"], "answer_summary": asum,
          "quality": {"answer_summary": asum}, "decision_trace": same_dt}
    ENG.finalize_answer_flags(p3)
    ck("A4 同一对象时不替换引用且 flags 正确",
       same_dt["answer_summary"] is p3["answer_summary"]
       and asum["has_answer"] is True and asum["no_answer"] is False)

    p4 = _scenario("答案文本。", (False, True))
    p4["decision_trace"] = {"answer_ready": False}
    p5 = _scenario("答案文本。", (False, True))
    p5["decision_trace"] = {"answer_summary": "bad"}
    ENG.finalize_answer_flags(p4)
    ENG.finalize_answer_flags(p5)
    ck("A5 decision_trace 缺失 / answer_summary 非 dict 不炸",
       p4["has_answer"] is True and p5["has_answer"] is True)


def group_b():
    ck("B1 版本两处 = 2.4.39",
       "Meta-DGTF-道生三阶模型 · V2.4.39" in ENG_SRC
       and '__version__ = "2.4.39"' in ENG_SRC)
    ck("B2 源码含 dt 副本同步块且唯一",
       ENG_SRC.count('_dts39["answer"]') == 0
       and ENG_SRC.count("for _k39 in (\"answer\", \"has_answer\", \"no_answer\"):") == 1)


def group_c():
    m1_src = ENG_SRC.replace(
        "    if isinstance(_dts39, dict) and _dts39 is not asum:\n"
        "        for _k39 in (\"answer\", \"has_answer\", \"no_answer\"):\n"
        "            _dts39[_k39] = asum.get(_k39)\n",
        "    pass\n", 1)
    ck("C1.a 变异体源码被改写", m1_src != ENG_SRC)
    m1 = _load_engine("dgtf_v2439_m1", m1_src)
    p1 = _scenario("答案。", (False, True))
    m1.finalize_answer_flags(p1)
    ck("C1.b 变异体：去掉副本同步 ⇒ dt 仍是 no_answer=True（判红）",
       p1["decision_trace"]["answer_summary"]["no_answer"] is True
       and p1["decision_trace"]["answer_summary"]["has_answer"] is False)

    m2_src = ENG_SRC.replace(
        "        for _k39 in (\"answer\", \"has_answer\", \"no_answer\"):\n",
        "        for _k39 in (\"answer\", \"has_answer\"):\n", 1)
    ck("C2.a 变异体源码被改写", m2_src != ENG_SRC)
    m2 = _load_engine("dgtf_v2439_m2", m2_src)
    p2 = _scenario("答案。", (False, True))
    m2.finalize_answer_flags(p2)
    ck("C2.b 变异体：漏同步 no_answer ⇒ dt 仍 True（判红）",
       p2["decision_trace"]["answer_summary"]["no_answer"] is True)

    m3_src = ENG_SRC.replace(
        "    _dt39 = packed.get(\"decision_trace\")\n",
        "    _dt39 = None\n", 1)
    ck("C3.a 变异体源码被改写", m3_src != ENG_SRC)
    m3 = _load_engine("dgtf_v2439_m3", m3_src)
    p3 = _scenario("答案。", (False, True))
    m3.finalize_answer_flags(p3)
    ck("C3.b 变异体：不取 decision_trace ⇒ dt 不同步（判红）",
       p3["decision_trace"]["answer_summary"]["no_answer"] is True)


if __name__ == "__main__":
    group_a()
    group_b()
    group_c()
    print("%d / %d" % (len(P), len(F)))
    print("PASS" if not F else "FAIL: " + ", ".join(F))
    raise SystemExit(0 if not F else 1)
