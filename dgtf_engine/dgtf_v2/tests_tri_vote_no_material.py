# -*- coding: utf-8 -*-
"""V2.4.31 判据：三态多票在无材料（刚拆解完）时按子问题文本本身投票。

根因（V2.4.26 / V2.4.30 两次真跑）：
- 三态多票在 decompose 之后立即调用，此时所有子问题都还没有答案/证据；
- 旧实现仍统一拼「现有答案：（无）/现有证据：（无）」并写「不要猜没有
  材料的东西」⇒ 本地模型老实弃权，3 票全空、每票再重试 2 次（6 次调用、
  约 4~6 分钟全废），最终「无有效票 → 保留拆解原标签」，多票形同虚设。
- 本版：抽出纯函数 `build_tri_vote_user(question, subs)`；全无材料时只给
  子问题文本（按三态定义判子问题本身）；至少一条有材料时保持原版式。

- A：build_tri_vote_user 纯函数（无材料 / 只有答案 / 只有证据列表 /
     混合 / 空列表 / evidence 字符串）
- B：真实 `MetaDGTF._adjudicate_sub_tristate_multi` 入口（无材料投票生效 /
     有材料保持证据版式 / 空票重试仍工作 / 无材料打一行 info 留痕）
- C：接线、版本与 3 个变异体判红
"""
from __future__ import annotations

import importlib.util
import json
import logging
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


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.31.py"


def _load_engine(name, src=None):
    src = src if src is not None else ENG_PATH.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG = _load_engine("dgtf_v2431_tvm")


def group_a():
    subs = [{"id": "s1", "question": "问题一", "decidability": "partial"},
            {"id": "s2", "question": "问题二", "decidability": "partial"}]
    u, has = ENG.build_tri_vote_user("原始Q", subs)
    ck("A1 全无材料 ⇒ has=False 且不出现「现有答案/证据/不要猜」",
       has is False and "现有答案" not in u and "现有证据" not in u
       and "不要猜没有材料" not in u, (has, u[:80]))
    ck("A2 全无材料 ⇒ 含原始问题与编号子问题，且注明此刻还没有答案与证据",
       "【原始问题】\n原始Q" in u and "  1. 问题一" in u
       and "  2. 问题二" in u and "此刻还没有答案与证据" in u, u[:120])

    subs2 = [{"id": "s1", "question": "问题一", "answer": "简要回答"}]
    u2, has2 = ENG.build_tri_vote_user("原始Q", subs2)
    ck("A3 有答案 ⇒ has=True，保留证据版式与「不要猜」",
       has2 is True and "现有答案：简要回答" in u2
       and "现有证据：（无）" in u2 and "不要猜没有材料" in u2, u2[:120])

    subs3 = [{"id": "s1", "question": "问题一",
              "citations": ["证据A", "证据B"]}]
    u3, has3 = ENG.build_tri_vote_user("原始Q", subs3)
    ck("A4 只有 citations ⇒ has=True，证据拼接",
       has3 is True and "现有证据：证据A；证据B" in u3
       and "现有答案：（无）" in u3, u3[:120])

    subs4 = [{"id": "s1", "question": "问题一", "answer": "有答案"},
             {"id": "s2", "question": "问题二"}]
    u4, has4 = ENG.build_tri_vote_user("原始Q", subs4)
    ck("A5 混合（一条有材料）⇒ has=True，两条都按证据版式（缺的写无）",
       has4 is True and "现有答案：有答案" in u4
       and "现有答案：（无）" in u4, u4[:160])

    ck("A6 空子问题列表 ⇒ ('', False)",
       ENG.build_tri_vote_user("Q", []) == ("", False))

    subs5 = [{"id": "s1", "question": "问题一", "evidence": "单条证据"}]
    u5, has5 = ENG.build_tri_vote_user("原始Q", subs5)
    ck("A7 evidence 字符串字段也计为材料",
       has5 is True and "现有证据：单条证据" in u5, u5[:120])


class _FakeVoteLLM:
    def __init__(self, n, label="decidable", empty_first=False):
        self.n = n
        self.label = label
        self.empty_first = empty_first
        self.REC = []

    def call(self, system, user, temperature=None, max_tokens=None, **kw):
        self.REC.append({"system": system, "user": user, **kw})
        if self.empty_first and len(self.REC) == 1:
            return '{"judgments": []}'
        return json.dumps({"judgments": [
            {"id": i, "reason": "因为", "decidability": self.label}
            for i in range(1, self.n + 1)]}, ensure_ascii=False)

    @staticmethod
    def parse_json(raw):
        try:
            return json.loads(raw)
        except Exception:  # noqa: BLE001
            return None


def _mk_self(llm, retry=0):
    o = SimpleNamespace()
    o.llm = llm
    o.config = {"actions": {"tri_vote_retry_empty": retry,
                            "tri_test_retest": False}}
    o.pools = {"1": SimpleNamespace(meta=[])}
    o._web_gate = None
    o._research_round_no = lambda: 1
    o._write_tri_stability = lambda subs, mode, flag: None
    o.vp = lambda *a, **k: None
    return o


class _H(logging.Handler):
    def __init__(self):
        super().__init__()
        self.recs = []

    def emit(self, r):
        self.recs.append(r.getMessage())


def _run_multi(eng, subs, llm, retry=0):
    o = _mk_self(llm, retry=retry)
    h = _H()
    _old_lvl = eng.logger.level
    eng.logger.addHandler(h)
    eng.logger.setLevel(logging.INFO)
    try:
        res = eng.MetaDGTF._adjudicate_sub_tristate_multi(o, subs, "原始Q")
    finally:
        eng.logger.removeHandler(h)
        eng.logger.setLevel(_old_lvl)
    return res, o, h.recs


def group_b():
    subs = [{"id": "s1", "question": "问题一", "decidability": "partial"},
            {"id": "s2", "question": "问题二", "decidability": "partial"}]
    llm = _FakeVoteLLM(2, label="decidable")
    res, o, recs = _run_multi(ENG, subs, llm)
    ck("B1 无材料 3 票都发出且有效：返回 (0, 2)（旧标签 partial ≠ 新 decidable）",
       res == (0, 2) and len(llm.REC) == 3, (res, len(llm.REC)))
    ck("B2 无材料票的 user 不再含「现有答案/不要猜」（不再诱导弃权）",
       all("现有答案" not in r["user"] and "不要猜没有材料" not in r["user"]
           for r in llm.REC),
       llm.REC[0]["user"][:120] if llm.REC else "")
    ck("B3 投票结果真的写回子问题标签",
       subs[0]["decidability"] == "decidable"
       and subs[1]["decidability"] == "decidable"
       and subs[0].get("_tri_judged") is True,
       (subs[0].get("decidability"), subs[1].get("decidability")))
    ck("B4 无材料路径打一行 info 留痕且无空票警告",
       any("子问题尚无答案/证据" in str(m) for m in recs)
       and not any("返回 0 条判决" in str(m) for m in recs),
       [m for m in recs if "三态多票" in str(m)][:4])

    subs2 = [{"id": "s1", "question": "问题一", "decidability": "partial",
              "answer": "已有答案"},
             {"id": "s2", "question": "问题二", "decidability": "partial"}]
    llm2 = _FakeVoteLLM(2, label="partial")
    res2, o2, recs2 = _run_multi(ENG, subs2, llm2)
    ck("B5 有材料时保持证据版式（含现有答案与不要猜）",
       res2 == (2, 2) and "现有答案：已有答案" in llm2.REC[0]["user"]
       and "不要猜没有材料" in llm2.REC[0]["user"],
       (res2, llm2.REC[0]["user"][:140] if llm2.REC else ""))
    ck("B6 有材料路径不打「尚无答案/证据」的 info",
       not any("子问题尚无答案/证据" in str(m) for m in recs2),
       [m for m in recs2 if "三态多票" in str(m)][:4])

    subs3 = [{"id": "s1", "question": "问题一", "decidability": "partial"},
            {"id": "s2", "question": "问题二", "decidability": "partial"}]
    llm3 = _FakeVoteLLM(2, label="decidable", empty_first=True)
    res3, o3, recs3 = _run_multi(ENG, subs3, llm3, retry=1)
    ck("B7 空票重试仍工作：首票空→重试后有效（4 次调用）",
       res3 == (0, 2) and len(llm3.REC) == 4
       and any("合法 dict 但空" in str(m) for m in recs3),
       (res3, len(llm3.REC)))


def group_c():
    src = ENG_PATH.read_text(encoding="utf-8")
    ck("C1 版本号两处 = 2.4.31",
       "Meta-DGTF-道生三阶模型 · V2.4.31" in src
       and '__version__ = "2.4.31"' in src)
    call_line = "        user, _has_mat = build_tri_vote_user(question, subs)\n"
    i_call = src.find(call_line)
    i_use = src.find("_sys_list = list(_TRI_VOTE_PROMPTS)")
    ck("C2 多票路径确实调用 build_tri_vote_user（且在投票循环之前）",
       src.count(call_line) == 1 and 0 <= i_call < i_use, (i_call, i_use))

    cond = "    if _has:\n        user = (\n"
    ck("C3a 变异体源码含材料分支条件", src.count(cond) == 1)
    m1 = _load_engine("dgtf_v2431_m1", src.replace(cond, "    if True:\n        user = (\n", 1))
    u1, has1 = m1.build_tri_vote_user("Q", [{"question": "问题一"}])
    ck("C3b 变异体：无材料也走证据版式 ⇒ A1 判红",
       has1 is False and "现有答案" in u1, u1[:80])

    mat = "        if _ans or _ev:\n            _has = True\n"
    ck("C4a 变异体源码含材料判定行", src.count(mat) == 1)
    m2 = _load_engine("dgtf_v2431_m2", src.replace(
        mat, "        if _ans:\n            _has = True\n", 1))
    u2, has2 = m2.build_tri_vote_user("Q", [{"question": "问题一",
                                             "citations": ["证据A"]}])
    ck("C4b 变异体：忽略证据 ⇒ A4 判红（按无材料处理）",
       has2 is False and "现有证据" not in u2, (has2, u2[:80]))

    m3 = _load_engine("dgtf_v2431_m3", src.replace(
        mat, "        if False:\n            _has = True\n", 1))
    u3, has3 = m3.build_tri_vote_user("Q", [{"question": "问题一",
                                             "answer": "有答案"}])
    ck("C4c 变异体：忽略材料 ⇒ A3 判红（有答案也按无材料处理）",
       has3 is False and "现有答案" not in u3, (has3, u3[:80]))


def main():
    group_a()
    group_b()
    group_c()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
