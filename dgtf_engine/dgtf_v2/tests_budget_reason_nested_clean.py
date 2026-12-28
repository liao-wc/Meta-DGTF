# -*- coding: utf-8 -*-
"""V2.4.38 判据：假「预算截断」读数在所有摘要/留痕出口一并清掉。

真跑证据（V2.4.30 packed）：
- outputs/20261228_040355_水的沸点是多少摄氏度.packed.json 与
  outputs/20261228_034718_天空为什么是蓝色的.packed.json 中
  quality.stop_reason 仍是「预算截断：本次运行未生成可用答案（used=…）」，
  decision_trace.answer_summary.stop_reason 同样残留；
- V2.4.34 只清了 answer_summary.stop_reason 与顶层 stop_reason。

覆盖：
  A：真实 finalize_answer_flags（嵌套清理 / 真截断保留 / 墙钟理由保留 / 无答案）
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


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.38.py"
ENG_SRC = ENG_PATH.read_text(encoding="utf-8")


def _load_engine(name, src=None):
    src = src if src is not None else ENG_SRC
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG = _load_engine("dgtf_v2438_eng")

FAKE = ("预算截断：本次运行未生成可用答案"
        "（used=21947 / effective_stop=1940000 / raw=2000000）")


def _packed(answer="水在标准大气压下的沸点是100摄氏度。", fake=FAKE,
            budget=None, include_dt=True):
    asum = {"answer": answer, "stop_reason": fake,
            "answer_ready_reason": fake}
    q = {"answer_summary": dict(asum), "stop_reason": fake,
         "answer_ready_reason": fake}
    dt = {"answer_summary": {"answer": answer, "stop_reason": fake,
                             "answer_ready_reason": fake},
          "stop_reason": fake}
    pk = {"budget": budget or {"raw_max_tokens": 2000000,
                               "effective_stop": 1940000,
                               "used_tokens": 21947,
                               "hard_hit": False, "ops_stop_hit": False,
                               "stop_reason": ""},
          "answer_summary": asum, "quality": q, "stop_reason": fake}
    if include_dt:
        pk["decision_trace"] = dt
    return pk


def group_a():
    p = _packed()
    ENG.finalize_answer_flags(p)
    q, dt = p["quality"], p["decision_trace"]
    fake_left = []
    for path, box in (("asum", p["answer_summary"]), ("packed", p),
                      ("q", q), ("dt", dt),
                      ("dt.asum", dt["answer_summary"])):
        for k in ("stop_reason", "answer_ready_reason"):
            v = str(box.get(k) or "")
            if v.startswith("预算截断："):
                fake_left.append(path + "." + k)
    ck("A1 有正文且未触线 ⇒ 嵌套假截断全清", fake_left == []
       and p["has_answer"] is True,
       ",".join(fake_left))
    ck("A2 answer_ready_reason 清空后不伪造替代文本",
       q.get("answer_ready_reason") == "")

    bud_hit = {"raw_max_tokens": 2000000, "effective_stop": 1940000,
               "used_tokens": 1940000, "hard_hit": True,
               "ops_stop_hit": False, "stop_reason": ""}
    p2 = _packed(budget=bud_hit)
    ENG.finalize_answer_flags(p2)
    ck("A3 真触预算线 ⇒ 各出口保留截断原因",
       all(str(b.get("stop_reason") or "").startswith("预算截断：")
           for b in (p2["answer_summary"], p2, p2["quality"],
                     p2["decision_trace"],
                     p2["decision_trace"]["answer_summary"])),
       str(p2["quality"].get("stop_reason")))

    wall = "墙钟预算到点（第 2 圈截断，续跑会重跑这一层）"
    p3 = _packed(fake=wall)
    ENG.finalize_answer_flags(p3)
    ck("A4 墙钟/非预算前缀理由原样保留",
       p3["quality"]["stop_reason"] == wall
       and p3["decision_trace"]["stop_reason"] == wall
       and p3["stop_reason"] == wall
       and p3["answer_summary"]["stop_reason"] == wall)

    p4 = _packed(answer="")
    ENG.finalize_answer_flags(p4)
    ck("A5 无答案时截断原因保留且 no_answer=True",
       p4["no_answer"] is True
       and str(p4["answer_summary"]["stop_reason"]).startswith("预算截断：")
       and str(p4["quality"].get("stop_reason")).startswith("预算截断："))

    p5 = _packed(include_dt=False)
    ENG.finalize_answer_flags(p5)
    p6 = _packed()
    p6["decision_trace"] = {"answer_summary": "bad"}
    ENG.finalize_answer_flags(p6)
    ck("A6 decision_trace 缺失/answer_summary 非 dict 不炸，quality 仍清",
       p5["quality"]["stop_reason"] == ""
       and p6["quality"]["stop_reason"] == ""
       and not str(p6["decision_trace"].get("stop_reason") or "").startswith("预算截断："),
       str((p5["quality"].get("stop_reason"), p6["quality"].get("stop_reason"))))


def group_b():
    ck("B1 版本两处 = 2.4.38",
       "Meta-DGTF-道生三阶模型 · V2.4.38" in ENG_SRC
       and '__version__ = "2.4.38"' in ENG_SRC)
    ck("B2 源码含嵌套清理循环且唯一",
       ENG_SRC.count("for _box in (asum, q, packed, _dt_clear, _dta_clear):") == 1)


def group_c():
    # M1：循环不执行
    m1_src = ENG_SRC.replace(
        "for _box in (asum, q, packed, _dt_clear, _dta_clear):",
        "for _box in ():", 1)
    m1 = _load_engine("dgtf_v2438_m1", m1_src)
    p1 = _packed()
    m1.finalize_answer_flags(p1)
    ck("C1 变异体：清理循环空转 ⇒ quality 假截断残留（判红）",
       str(p1["quality"]["stop_reason"]).startswith("预算截断：")
       and str(p1["decision_trace"]["answer_summary"]["stop_reason"]).startswith("预算截断："))

    # M2：循环漏掉 decision_trace 及副本
    m2_src = ENG_SRC.replace(
        "for _box in (asum, q, packed, _dt_clear, _dta_clear):",
        "for _box in (asum, q, packed):", 1)
    m2 = _load_engine("dgtf_v2438_m2", m2_src)
    p2 = _packed()
    m2.finalize_answer_flags(p2)
    ck("C2 变异体：漏清 decision_trace ⇒ dt 假截断残留（判红）",
       str(p2["decision_trace"]["stop_reason"]).startswith("预算截断：")
       and str(p2["decision_trace"]["answer_summary"]["stop_reason"]).startswith("预算截断："))

    # M3：去掉未触线守卫 ⇒ 真预算截断被误清
    m3_src = ENG_SRC.replace(
        "        if not _budget_hit(packed):\n"
        "            _dt_clear = packed.get(\"decision_trace\")",
        "        if True:\n"
        "            _dt_clear = packed.get(\"decision_trace\")", 1)
    ck("C3.a 变异体源码被改写", m3_src != ENG_SRC)
    m3 = _load_engine("dgtf_v2438_m3", m3_src)
    bud_hit = {"raw_max_tokens": 2000000, "effective_stop": 1940000,
               "used_tokens": 1940000, "hard_hit": True,
               "ops_stop_hit": False, "stop_reason": ""}
    p3 = _packed(budget=bud_hit)
    m3.finalize_answer_flags(p3)
    ck("C3.b 变异体：去掉未触线守卫 ⇒ 真截断原因被误清（判红）",
       p3["quality"]["stop_reason"] == "")


if __name__ == "__main__":
    group_a()
    group_b()
    group_c()
    print("%d / %d" % (len(P), len(F)))
    print("PASS" if not F else "FAIL: " + ", ".join(F))
    raise SystemExit(0 if not F else 1)
