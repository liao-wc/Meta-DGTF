# -*- coding: utf-8 -*-
"""V2.4.34 判据：未触预算线不扣「预算截断」帽子 + 清掉旧假截断原因。

真跑证据（V2.4.30，outputs/20261228_034718_天空为什么是蓝色的.packed.json）：
- budget: used_tokens=51767 / effective_stop=1940000（2.7%），
  hard_hit=false、ops_stop_hit=false、stop_reason=""；
- answer_summary.answer 1102 字完整回答，has_answer=True；
- 但 answer_summary.stop_reason 与顶层 stop_reason 仍写着
  「预算截断：本次运行未生成可用答案（used=45016 / ...）」——
  打包期答案为空时由 _budget_stop_reason 默认分支写入，后续答案装配
  产出正文后未清除，读数与事实相反。

- A：_budget_hit / _budget_stop_reason 纯函数（真触线 / 未触线 / 停机码）
- B：真实 finalize_answer_flags（假截断清除 / 真截断保留 / 墙钟理由保留）
- C：版本/接线与 3 个变异体判红
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.34.py"


def _load_engine(name, src=None):
    src = src if src is not None else ENG_SRC
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG_SRC = ENG_PATH.read_text(encoding="utf-8")
ENG = _load_engine("dgtf_v2434_budget_reason")


def _packed(answer="", budget=None, stop_reason="", ready_reason=""):
    asum = {"answer": answer, "has_answer": bool(answer),
            "no_answer": not bool(answer),
            "stop_reason": stop_reason,
            "answer_ready_reason": ready_reason}
    return {"budget": budget or {"raw_max_tokens": 2000000,
                                 "effective_stop": 1940000,
                                 "used_tokens": 51767,
                                 "hard_hit": False, "ops_stop_hit": False,
                                 "stop_reason": ""},
            "answer_summary": asum,
            "quality": {"answer_summary": asum},
            "stop_reason": stop_reason}


def group_a():
    p = _packed()
    ck("A1 未触预算线时 _budget_hit=False", ENG._budget_hit(p) is False)
    r = ENG._budget_stop_reason(p, None)
    ck("A2 未触线 ⇒ 不扣「预算截断」帽子",
       "预算截断" not in r and "本次运行未生成可用答案" in r
       and "used=51767" in r and "effective_stop=1940000" in r, r)
    p_hard = _packed(budget={"used_tokens": 1940000, "effective_stop": 1940000,
                             "raw_max_tokens": 2000000, "hard_hit": True,
                             "ops_stop_hit": False, "stop_reason": ""})
    ck("A3 hard_hit ⇒ 预算截断：答案装配阶段无可用预算",
       ENG._budget_hit(p_hard) is True
       and "预算截断：答案装配阶段无可用预算" in ENG._budget_stop_reason(p_hard))
    p_ops = _packed(budget={"used_tokens": 1640000, "effective_stop": 1940000,
                            "raw_max_tokens": 2000000, "hard_hit": False,
                            "ops_stop_hit": True, "stop_reason": ""})
    ck("A4 ops_stop_hit ⇒ 真预算截断",
       ENG._budget_hit(p_ops) is True
       and "预算截断" in ENG._budget_stop_reason(p_ops))
    ck("A5 llm.budget_stop_reason 停机码生效（优先于 budget.stop_reason）",
       "ops/eval 阶段已触及答案预留线" in ENG._budget_stop_reason(
           p, SimpleNamespace(budget_stop_reason="ops_budget_reserved")))
    ck("A6 hard_budget_exhausted 停机码生效",
       "无可用预算" in ENG._budget_stop_reason(
           p, SimpleNamespace(budget_stop_reason="hard_budget_exhausted")))
    ck("A7 budget 字段损坏不炸",
       "预算截断" not in ENG._budget_stop_reason({"budget": "bad"}))


def group_b():
    # B1：真跑复现——打包期写假截断，答案装配后产出正文
    p = _packed(answer="天空呈蓝色主要因为瑞利散射，短波蓝光被更强散射。",
                stop_reason="预算截断：本次运行未生成可用答案（used=45016 / effective_stop=1940000 / raw=2000000）")
    ENG.finalize_answer_flags(p)
    ck("B1a 有正文 ⇒ 清掉 answer_summary 假预算截断",
       p["answer_summary"]["stop_reason"] == "")
    ck("B1b 有正文 ⇒ 清掉顶层假预算截断",
       p["stop_reason"] == "")
    ck("B1c has_answer / no_answer 语义不变",
       p["has_answer"] is True and p["no_answer"] is False
       and p["answer_summary"]["has_answer"] is True)
    # B2：真触预算线且无答案 ⇒ 保留预算截断原因
    p2 = _packed(answer="", budget={"used_tokens": 1940000,
                                    "effective_stop": 1940000,
                                    "raw_max_tokens": 2000000,
                                    "hard_hit": True, "ops_stop_hit": False,
                                    "stop_reason": ""},
                 stop_reason="预算截断：答案装配阶段无可用预算（used=1940000）")
    ENG.finalize_answer_flags(p2, "预算截断：答案装配阶段无可用预算")
    ck("B2 真预算截断且无答案 ⇒ 保留原因且 answer_ready=False",
       "预算截断" in p2["answer_summary"]["stop_reason"]
       and p2["no_answer"] is True
       and p2["quality"]["answer_ready"] is False)
    # B3：墙钟预算到点理由（非「预算截断：」前缀）原样保留
    p3 = _packed(answer="水的沸点在标准大气压下是 100 摄氏度。",
                 stop_reason="墙钟预算到点（第 2 圈截断，续跑会重跑这一层）")
    ENG.finalize_answer_flags(p3)
    ck("B3 墙钟截断理由不被误清",
       p3["stop_reason"] == "墙钟预算到点（第 2 圈截断，续跑会重跑这一层）")
    # B4：无答案且未触预算线 ⇒ 落「本次运行未生成可用答案」而非预算截断
    p4 = _packed()
    ENG.finalize_answer_flags(p4)
    ck("B4 无答案但未触预算线 ⇒ 诚实原因",
       "预算截断" not in p4["answer_summary"]["stop_reason"]
       and "本次运行未生成可用答案" in p4["answer_summary"]["stop_reason"],
       p4["answer_summary"]["stop_reason"])


def group_c():
    s = ENG_SRC
    ck("C0 版本两处 = 2.4.34",
       "Meta-DGTF-道生三阶模型 · V2.4.34" in s
       and '__version__ = "2.4.34"' in s)
    ck("C1 接线：_budget_hit + 两处清理",
       s.count("def _budget_hit(") == 1
       and s.count('startswith("预算截断：")') == 2)
    guard_old = """    if not _budget_hit(packed, llm):
        return "本次运行未生成可用答案" + tail
"""
    ck("C2.a 源码含未触线守卫", s.count(guard_old) == 1)
    m1 = _load_engine("dgtf_v2434_m1", s.replace(guard_old, "", 1))
    ck("C2.b 变异体：去掉未触线守卫 ⇒ 判红（假预算截断）",
       "预算截断" in m1._budget_stop_reason(_packed(), None))
    clear_old = """        if (not _budget_hit(packed)
                and str(asum.get("stop_reason") or "").startswith("预算截断：")):
            asum["stop_reason"] = ""
"""
    ck("C3.a 源码含 clearing 块", s.count(clear_old) == 1)
    m2 = _load_engine("dgtf_v2434_m2", s.replace(clear_old, "", 1))
    p2 = _packed(answer="瑞利散射导致天空呈蓝色。",
                 stop_reason="预算截断：本次运行未生成可用答案（used=45016）")
    m2.finalize_answer_flags(p2)
    ck("C3.b 变异体：不清 answer_summary 假截断 ⇒ 判红",
       "预算截断" in p2["answer_summary"]["stop_reason"])
    clear_top = """        if (not _budget_hit(packed)
                and str(packed.get("stop_reason") or "").startswith("预算截断：")):
            packed["stop_reason"] = ""
"""
    ck("C4.a 源码含顶层清理块", s.count(clear_top) == 1)
    m3 = _load_engine("dgtf_v2434_m3", s.replace(clear_top, "", 1))
    p3 = _packed(answer="瑞利散射导致天空呈蓝色。",
                 stop_reason="预算截断：本次运行未生成可用答案（used=45016）")
    m3.finalize_answer_flags(p3)
    ck("C4.b 变异体：不清顶层假截断 ⇒ 判红",
       "预算截断" in p3["stop_reason"])


if __name__ == "__main__":
    group_a()
    group_b()
    group_c()
    print("%d / %d" % (len(P), len(F)))
    print("PASS" if not F else "FAIL: " + ", ".join(F))
    raise SystemExit(0 if not F else 1)
