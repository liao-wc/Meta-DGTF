# -*- coding: utf-8 -*-
"""V2.4.33 判据：合并展开阳视角 0 条候选时对称补跑（不静默丢半边）。

真跑证据（V2.4.30，actions.merge_expand=true，问题「天空为什么是蓝色的」）：
- 合并展开输出跑成瑞利散射散文，不是「- [kind] 描述」候选行；
- 旧实现只在缺「===== 阴 =====」标记时补跑阴视角，阳视角解析 0 条却从不
  补跑 ⇒ 连续两圈 0 候选 / 0 & / 空转（2 次 merge + 2 次 fixup 全废）。
- 本版抽出纯函数 `_split_merged_segments(raw, label1, marker)`，
  并在 seg0 解析 0 条时对称补跑 prompt0/user0（stage 复用
  expand_pair_merged_fixup）；仍无候选则保持 0，不造候选。

- A：_split_merged_segments 纯函数
- B：真实 MetaDGTF._expand_pair_merged_once 入口（散文/缺标记/正常/去重/红线）
- C：版本/接线与 3 个变异体判红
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


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.33.py"


def _load_engine(name, src=None):
    src = src if src is not None else ENG_SRC
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG_SRC = ENG_PATH.read_text(encoding="utf-8")
ENG = _load_engine("dgtf_v2433_merge_fix")
SPLIT = ENG._split_merged_segments


class _FakeLLM:
    def __init__(self, by_stage):
        self.by_stage = by_stage
        self.calls = []

    def call(self, system, user, temperature=None, max_tokens=0, stage=""):
        self.calls.append({"stage": stage, "system": system, "user": user,
                           "temperature": temperature, "max_tokens": max_tokens})
        vals = self.by_stage.get(stage, [])
        return vals.pop(0) if vals else ""


def _mk_engine(by_stage, verbose=False):
    eng = object.__new__(ENG.DGTF)
    eng.config = {}
    eng.llm = _FakeLLM(by_stage)
    eng.verbose = verbose
    eng.vp = lambda *a, **k: None
    eng._self_block = lambda: ""
    return eng


JOBS = (("阳", "阳视角提示词", "共同问题文本"),
        ("阴", "阴视角提示词", "共同问题文本"))

Y0 = "- [concept] 瑞利散射强度与波长四次方成反比"
Y1 = "- [question] 人眼对蓝光与紫光的敏感度差异如何量化"
N0 = "- [thread] 大气臭氧对紫光的吸收比例有多大"
N1 = "- [concept] 太阳光谱蓝光能量高于紫光的分布曲线"
PROSE = "天空呈现蓝色，主要归因于瑞利散射机制。太阳光由多种颜色混合而成。"


def group_a():
    a, b = SPLIT(Y0 + "\n===== 阴 =====\n" + N0, "阴")
    ck("A1 精确标记切分", a.strip() == Y0 and b.strip() == N0)
    a, b = SPLIT(Y0 + "\n---阴---\n" + N0, "阴")
    ck("A2 容错标记切分", a.strip() == Y0 and b.strip() == N0)
    a, b = SPLIT(PROSE, "阴")
    ck("A3 无标记 ⇒ seg1=None", a == PROSE and b is None)
    a, b = SPLIT("", "阴")
    ck("A4 空输出不炸", a == "" and b is None)
    a, b = SPLIT(None, "阴", "===== 阴 =====")
    ck("A5 None 输出不炸", a == "" and b is None)
    a, b = SPLIT(Y0 + "\n===== 阴 =====\n影\n===== 阴 =====\n" + N0, "阴")
    ck("A6 精确标记优先于容错行", a.strip() == Y0 and "===== 阴 =====" in b)


def group_b():
    # B1：合并输出散文（0 条候选）+ 缺阴标记 ⇒ 阴阳都补跑
    eng = _mk_engine({"expand_pair_merged": [PROSE],
                      "expand_pair_merged_fixup": [Y0 + "\n" + Y1,
                                                   N0 + "\n" + N1]})
    out = eng._expand_pair_merged_once(JOBS)
    stages = [c["stage"] for c in eng.llm.calls]
    ck("B1a 真实入口：散文输出触发两次对称补跑",
       stages == ["expand_pair_merged", "expand_pair_merged_fixup",
                  "expand_pair_merged_fixup"], stages)
    ck("B1b 补跑用各自视角的 prompt/user",
       "阴视角提示词" in eng.llm.calls[1]["system"]
       and "阳视角提示词" in eng.llm.calls[2]["system"]
       and all(c["user"] == "共同问题文本" for c in eng.llm.calls))
    ck("B1c 4 条候选按阳先阴后、source 正确",
       len(out) == 4 and [c.source for c in out] == ["阳", "阳", "阴", "阴"],
       [(c.source, c.desc) for c in out])

    # B2：标记存在但阳段散文，阴段有效 ⇒ 只补跑阳，不补跑阴
    eng2 = _mk_engine({"expand_pair_merged": [PROSE + "\n===== 阴 =====\n" + N0],
                       "expand_pair_merged_fixup": [Y0]})
    out2 = eng2._expand_pair_merged_once(JOBS)
    ck("B2a 只补跑阳视角（阴段已有候选不重跑）",
       [c["stage"] for c in eng2.llm.calls]
       == ["expand_pair_merged", "expand_pair_merged_fixup"]
       and "阳视角提示词" in eng2.llm.calls[1]["system"])
    ck("B2b 阳补跑 + 阴原段共 2 条",
       len(out2) == 2 and [c.source for c in out2] == ["阳", "阴"],
       [(c.source, c.desc) for c in out2])

    # B3：阳段正常 + 缺阴标记 ⇒ 保持原有仅补跑阴行为
    eng3 = _mk_engine({"expand_pair_merged": [Y0],
                       "expand_pair_merged_fixup": [N0]})
    out3 = eng3._expand_pair_merged_once(JOBS)
    ck("B3a 阳段正常时不补跑阳（仍只补跑阴）",
       len(eng3.llm.calls) == 2
       and "阴视角提示词" in eng3.llm.calls[1]["system"])
    ck("B3b 结果阳+阴各 1 条",
       len(out3) == 2 and [c.source for c in out3] == ["阳", "阴"])

    # B4：合并与补跑全散文 ⇒ 0 条，不造候选（红线）
    eng4 = _mk_engine({"expand_pair_merged": [PROSE],
                       "expand_pair_merged_fixup": [PROSE, PROSE]})
    out4 = eng4._expand_pair_merged_once(JOBS)
    ck("B4 全散文仍 0 条（此处未生，不造候选）", out4 == [], out4)

    # B5：补跑阳与已有阴段去重仍生效
    eng5 = _mk_engine({"expand_pair_merged": [PROSE + "\n===== 阴 =====\n" + N0],
                       "expand_pair_merged_fixup": [N0 + "\n" + Y0]})
    out5 = eng5._expand_pair_merged_once(JOBS)
    ck("B5 补跑阳段与阴段相似候选去重",
       len(out5) == 2 and len({c.desc for c in out5}) == 2,
       [(c.source, c.desc) for c in out5])


def group_c():
    s = ENG_SRC
    ck("C0 版本两处 = 2.4.33",
       "Meta-DGTF-道生三阶模型 · V2.4.33" in s
       and '__version__ = "2.4.33"' in s)
    ck("C1 接线：纯函数与对称补跑均存在",
       s.count("def _split_merged_segments(") == 1
       and s.count('stage="expand_pair_merged_fixup"') == 2)
    fix0 = """        if not c0:
            self.vp(f"   ⚠️ 合并输出{label0}视角 0 条候选，"
                    f"补跑{label0}视角（不丢内容）")
            try:
                fix0 = self.llm.call(prompt0, user0, 0.9, 1500,
                                     stage="expand_pair_merged_fixup") or ""
            except Exception as e:
                logger.warning("补跑%s失败: %s", label0, e)
                fix0 = ""
            for line in fix0.splitlines():
                c = self._parse_candidate_line(line)
                if not c:
                    continue
                if any(_similar(c.desc, s, _DUP_SIM) for s in seen):
                    continue
                seen.append(c.desc)
                c.source = label0
                out.append(c)
"""
    ck("C2.a 源码含对称补跑块", s.count(fix0) == 1)
    m1 = _load_engine("dgtf_v2433_m1", s.replace(fix0, "", 1))
    e1 = object.__new__(m1.DGTF)
    e1.config, e1.verbose = {}, False
    e1.vp = lambda *a, **k: None
    e1._self_block = lambda: ""
    e1.llm = _FakeLLM({"expand_pair_merged": [PROSE],
                       "expand_pair_merged_fixup": [Y0, N0]})
    ck("C2.b 变异体：去掉阳补跑 ⇒ 判红（只剩阴 1 条）",
       len(e1._expand_pair_merged_once(JOBS)) == 1)
    m2 = _load_engine("dgtf_v2433_m2", s.replace("        if not c0:\n",
                                                  "        if False:\n", 1))
    e2 = object.__new__(m2.DGTF)
    e2.config, e2.verbose = {}, False
    e2.vp = lambda *a, **k: None
    e2._self_block = lambda: ""
    e2.llm = _FakeLLM({"expand_pair_merged": [PROSE + "\n===== 阴 =====\n" + N0],
                       "expand_pair_merged_fixup": [Y0]})
    ck("C3 变异体：阳 0 条检测恒假 ⇒ 判红（阳视角丢失）",
       [c.source for c in e2._expand_pair_merged_once(JOBS)] == ["阴"])
    m3 = _load_engine("dgtf_v2433_m3", s.replace(
        '        seg0, seg1 = _split_merged_segments(raw or "", label1, marker)\n',
        '        seg0, seg1 = raw or "", None\n', 1))
    e3 = object.__new__(m3.DGTF)
    e3.config, e3.verbose = {}, False
    e3.vp = lambda *a, **k: None
    e3._self_block = lambda: ""
    e3.llm = _FakeLLM({"expand_pair_merged": [Y0 + "\n===== 阴 =====\n" + N0],
                       "expand_pair_merged_fixup": [N0]})
    out3 = e3._expand_pair_merged_once(JOBS)
    ck("C4 变异体：去掉分段函数接线 ⇒ 判红（阴段被吞进阳、多余补跑阴）",
       [c["stage"] for c in e3.llm.calls]
       == ["expand_pair_merged", "expand_pair_merged_fixup"]
       and not any(c.source == "阴" for c in out3),
       [(c.source, c.desc) for c in out3])


if __name__ == "__main__":
    group_a()
    group_b()
    group_c()
    print("%d / %d" % (len(P), len(F)))
    print("PASS" if not F else "FAIL: " + ", ".join(F))
    raise SystemExit(0 if not F else 1)
