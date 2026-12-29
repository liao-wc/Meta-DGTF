# -*- coding: utf-8 -*-
"""V2.4.41 判据：选择题直答分支原地共享 answer_summary（不再 dict 复制）。

证据（V2.4.40 引擎真实 save_result 复现）：
- choice_solver 分支 `_as0 = dict(result.get("answer_summary") or {})` 复制
  原 summary，`_q0.update({"answer_summary": dict(_as0), ...})` 再复制；
  decision_trace.answer_summary 仍指旧对象；
- 实测落盘后 asum = answer B / choice_solver_direct / verified_choice，而
  dt 副本仍是 no_answer、丢 answer_source/answer_status/answer_quality。

覆盖：
  A：真实 save_result 入口（V2.4.41）选择题落盘后三出口一致
  B：版本与源码锚点
  C：3 个变异体（提取真实引擎 choice 代码块执行）判红
"""
from __future__ import annotations

import glob
import importlib.util
import json
import os
import sys
import tempfile
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path.insert(0, str(HERE.parent))

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.41.py"
ENG_SRC = ENG_PATH.read_text(encoding="utf-8")

BLOCK_START = "        _cs0 = result.get(\"choice_solver\") or {}\n"
BLOCK_END = '                        "answer_ready_reason": _as0["answer_ready_reason"]})\n'
_i0 = ENG_SRC.find(BLOCK_START)
_i1 = ENG_SRC.find(BLOCK_END)
assert _i0 > 0 and _i1 > _i0, "choice 代码块锚点缺失"
CHOICE_BLOCK = ENG_SRC[_i0:_i1 + len(BLOCK_END)]


def _load_engine(name, src=None):
    src = src if src is not None else ENG_SRC
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


def _packed_candidates():
    """outputs/ 不随仓库分发；干净 checkout 下为空。"""
    return sorted(glob.glob(str(ROOT / "outputs" / "*.packed.json")),
                  key=os.path.getmtime)


def _synthetic_result():
    """不依赖回放数据的真实字段形状，供 choice 代码块/变异体判据使用。"""
    asum = {"answer": "", "has_answer": False, "no_answer": True}
    return {
        "id": "run_test_choice_v2441",
        "question": "\nA. 选项一\nB. 选项二\nC. 选项三\nD. 选项四\n",
        "question_text": "\nA. 选项一\nB. 选项二\nC. 选项三\nD. 选项四\n",
        "choice_solver": {"answer": "B", "reason": "排除 A/C/D"},
        "answer_summary": asum,
        "quality": {"answer_summary": asum, "process_ready": True},
        "decision_trace": {"answer_summary": asum,
                           "answer_ready": False,
                           "raw_answer_ready": False},
    }


def _base_result():
    cands = _packed_candidates()
    if not cands:
        raise FileNotFoundError("no outputs/*.packed.json replay data")
    base = json.loads(Path(cands[-1]).read_text(encoding="utf-8"))
    asum = {"answer": "", "has_answer": False, "no_answer": True}
    base["id"] = "run_test_choice_v2441"
    base["question"] = "\nA. 选项一\nB. 选项二\nC. 选项三\nD. 选项四\n"
    base["question_text"] = base["question"]
    base["choice_solver"] = {"answer": "B", "reason": "排除 A/C/D"}
    base["answer_summary"] = asum
    base["quality"] = {"answer_summary": asum, "process_ready": True}
    base["decision_trace"] = {"answer_summary": asum,
                              "answer_ready": False,
                              "raw_answer_ready": False}
    return base


def group_a():
    if not _packed_candidates():
        # 与 tests_all / tests_core / tests_l0 同约定：干净 checkout 显式 SKIP，
        # 不能因本地回放数据缺失让 CI 红（--require-replay 时才判失败）。
        if os.getenv("DGTF_REQUIRE_REPLAY") == "1":
            ck("A0 真实 packed 回放数据存在", False, "no outputs/*.packed.json")
        else:
            print("  · SKIP 真实 save_result 选择题回放（无 outputs 回放数据）")
        return
    eng = _load_engine("dgtf_v2441_eng")
    base = _base_result()
    out = eng.save_result(base, save_dir=tempfile.mkdtemp())
    pk = json.loads(Path(str(out).replace(".md", ".packed.json")).read_text(
        encoding="utf-8"))
    a = pk.get("answer_summary") or {}
    q = (pk.get("quality") or {}).get("answer_summary") or {}
    dt = (pk.get("decision_trace") or {}).get("answer_summary") or {}
    ck("A1 save_result 选择题答案落盘为 B / choice_solver_direct",
       a.get("answer") == "B" and a.get("answer_status") == "choice_solver_direct"
       and a.get("answer_quality") == "verified_choice", str(a)[:160])
    ck("A2 quality.answer_summary 与 answer_summary 字段一致",
       q.get("answer") == a.get("answer")
       and q.get("answer_status") == a.get("answer_status")
       and q.get("answer_ready") == a.get("answer_ready")
       and q.get("answer_ready_reason") == a.get("answer_ready_reason"),
       str(q)[:160])
    ck("A3 decision_trace.answer_summary 与最终 answer_summary 全字段一致",
       dt == a, str([k for k in sorted(set(a) | set(dt))
                     if a.get(k) != dt.get(k)])[:160])


def group_b():
    ck("B1 版本两处 = 2.4.41",
       "Meta-DGTF-道生三阶模型 · V2.4.41" in ENG_SRC
       and '__version__ = "2.4.41"' in ENG_SRC)
    ck("B2 源码不再 dict 复制 _as0 / quality summary",
       "dict(_as0)" not in ENG_SRC
       and '            _as0 = result.get("answer_summary")\n' in ENG_SRC
       and '"answer_summary": _as0, "answer_source": "choice_solver"' in ENG_SRC)
    ck("B3 choice 块锚点唯一",
       ENG_SRC.count(BLOCK_START) == 1
       and ENG_SRC.count(BLOCK_END) == 1)


def _run_block(src_block):
    base = _synthetic_result()
    asum = base["answer_summary"]
    ns = {"result": base}
    exec(compile(textwrap.dedent(src_block), str(ENG_PATH), "exec"), ns)
    return (base, asum, base.get("answer_summary"),
            (base.get("quality") or {}).get("answer_summary"),
            ((base.get("decision_trace") or {}).get("answer_summary")))


def group_c():
    b0, a0, new0, q0, dt0 = _run_block(CHOICE_BLOCK)
    ck("C0 真实 choice 块：原地共享同一对象",
       new0 is a0 and q0 is a0 and dt0 is a0
       and a0.get("answer") == "B" and a0.get("answer_status") == "choice_solver_direct")

    m1 = CHOICE_BLOCK.replace(
        '            _as0 = result.get("answer_summary")\n'
        '            if not isinstance(_as0, dict):\n'
        '                _as0 = {}\n',
        '            _as0 = dict(result.get("answer_summary") or {})\n', 1)
    ck("C1.a 变异体1 源码被改写", m1 != CHOICE_BLOCK)
    b1, a1, new1, q1, dt1 = _run_block(m1)
    ck("C1.b 变异体：恢复 dict 复制 ⇒ dt 副本丢答案状态（判红）",
       new1 is not a1
       and dt1 is a1
       and dt1.get("answer_status") != "choice_solver_direct")

    m2 = CHOICE_BLOCK.replace(
        '"answer_summary": _as0, "answer_source": "choice_solver"',
        '"answer_summary": dict(_as0), "answer_source": "choice_solver"', 1)
    ck("C2.a 变异体2 源码被改写", m2 != CHOICE_BLOCK)
    b2, a2, new2, q2, dt2 = _run_block(m2)
    ck("C2.b 变异体：quality 再复制 ⇒ q 与最终 summary 不同对象（判红）",
       q2 is not new2)

    m3 = CHOICE_BLOCK.replace(
        '"answer": str(_cs0.get("answer")),',
        '"answer": "",', 1)
    ck("C3.a 变异体3 源码被改写", m3 != CHOICE_BLOCK)
    b3, a3, new3, q3, dt3 = _run_block(m3)
    ck("C3.b 变异体：答案字段不写入 ⇒ answer 为空（判红）",
       a3.get("answer") == "")


if __name__ == "__main__":
    group_a()
    group_b()
    group_c()
    print("%d / %d" % (len(P), len(F)))
    print("PASS" if not F else "FAIL: " + ", ".join(F))
    raise SystemExit(0 if not F else 1)
