# -*- coding: utf-8 -*-
"""V2.4.37 判据：最终答案冻结后补算直给归一（answer_directness）。

真跑证据（V2.4.30 packed）：
- 20261228_040355：answer_directness.original_chars=0、direct_answer=""，
  而最终 answer 155 字；
- 20261228_034718：同样 original_chars=0 vs 681 字正文。
根因：打包期 extract(question, _ans0) 时答案尚未生成，后续正文落盘未补算，
显式「只给最终数字/只给选项字母」的题直给归一被静默跳过。

覆盖：
  A：align_final 纯函数（读数刷新 / 直给归一 / 幂等 / 非直给不动正文）
  B：真实 V2.4.37 引擎冻结块实跑 + 调用顺序
  C：版本锚点与 3 个变异体判红
"""
from __future__ import annotations

import importlib.util
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


AD_PATH = HERE / "answer_directness.py"
ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.37.py"
AD_SRC = AD_PATH.read_text(encoding="utf-8")
ENG_SRC = ENG_PATH.read_text(encoding="utf-8")


def _load_mod(name, path, src):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(path)
    sys.modules[name] = mod
    exec(compile(src, str(path), "exec"), mod.__dict__)
    return mod


AD = _load_mod("dgtf_v2437_ad", AD_PATH, AD_SRC)

FREEZE_ANCHOR = """    # ★ [V2.4.37] 直给归一最终对齐：打包期 extract(question, _ans0) 时
    #   答案可能尚未生成（真跑 original_chars=0）；停止点/回退补出正文后
    #   在此补算，只对 wants_direct 的题改正文，且先于层级/门禁/卫生读出。
    try:
        from dgtf_v2.answer_directness import align_final as _ad_align
        _ad_align(result, at="final_answer_frozen")
    except Exception as _ad_e:  # noqa: BLE001
        logger.warning("直给归一最终对齐失败（不阻断）：%s", _ad_e)
"""


class _QuietLogger:
    def warning(self, *a, **k):
        pass


LONG_ANS = ("在标准大气压（101.325 kPa）下，纯水的沸点是100摄氏度。\n\n"
            "保留的张力/未判定：\n残余风险：\n证伪条件：标准大气压下100摄氏度。")


def _packed(question, answer):
    asum = {"answer": answer}
    return {"question": question, "answer_summary": asum,
            "quality": {"answer_summary": asum}}


def group_a():
    r = _packed("水的沸点是多少摄氏度", LONG_ANS)
    out = AD.align_final(r)
    ck("A1 真跑复现：非直给题只刷新 original_chars，正文不动",
       out["original_chars"] == len(LONG_ANS)
       and out["applied"] is False and out["changed_answer"] is False
       and r["answer_summary"]["answer"] == LONG_ANS
       and out["aligned_at"] == "final_answer_frozen", str(out))
    r2 = _packed("只给最终数字：水的沸点是？", LONG_ANS)
    out2 = AD.align_final(r2)
    ck("A2 显式直给数值题 ⇒ 正文归一为 100 且原文留存",
       out2["applied"] is True and out2["changed_answer"] is True
       and r2["answer_summary"]["answer"] == "100"
       and r2["answer_full"] == LONG_ANS
       and r2["answer_directness"] is out2
       and out2["rule"] in ("leading_numeric", "explicit_or_last_numeric"),
       str(out2))
    r3 = _packed("单选题（选项 A/B/C/D），只给选项字母", "正确答案是 B。\n\n说明略")
    out3 = AD.align_final(r3)
    ck("A3 显式直给选项题 ⇒ 正文归一为 B",
       out3["applied"] is True and r3["answer_summary"]["answer"] == "B"
       and out3["changed_answer"] is True, str(out3))
    r4 = _packed("只给最终数字：1+1=？", "2")
    out4 = AD.align_final(r4)
    ck("A4 已经是短答案 ⇒ 不重复改写（changed=False）",
       out4["applied"] is True and out4["changed_answer"] is False
       and r4["answer_summary"]["answer"] == "2"
       and "answer_full" not in r4, str(out4))
    r5 = _packed("只给最终数字：水的沸点是？", LONG_ANS)
    AD.align_final(r5)
    a_once = r5["answer_summary"]["answer"]
    AD.align_final(r5)
    ck("A5 幂等：连续两次调用答案不再变化",
       r5["answer_summary"]["answer"] == a_once == "100")
    ck("A6 非 dict / 无 answer_summary 不炸",
       AD.align_final("bad") == {}
       and AD.align_final({"question": "q"}).get("original_chars") == 0)


def group_b():
    ck("B1 引擎含唯一冻结块", ENG_SRC.count(FREEZE_ANCHOR) == 1)
    r = _packed("只给最终数字：水的沸点是？", LONG_ANS)
    ns = {"result": r, "logger": _QuietLogger()}
    exec(compile(textwrap.dedent(FREEZE_ANCHOR), str(ENG_PATH), "exec"), ns)
    ck("B2 引擎冻结块实跑：直给题正文归一且留原文",
       r["answer_summary"]["answer"] == "100"
       and r["answer_full"] == LONG_ANS
       and r["answer_directness"]["changed_answer"] is True, str(r["answer_summary"]))
    i_ad = ENG_SRC.find("from dgtf_v2.answer_directness import align_final")
    i_ah = ENG_SRC.find("from dgtf_v2.answer_hierarchy import build as _ah_build")
    i_ag = ENG_SRC.find("from dgtf_v2.answer_gates import align_final_answer")
    i_hy = ENG_SRC.find("from dgtf_v2.answer_hygiene import refresh_final")
    ck("B3 调用顺序：直给归一先于层级/门禁/卫生",
       -1 < i_ad < i_ah < i_ag < i_hy, str((i_ad, i_ah, i_ag, i_hy)))


def group_c():
    ck("C0 版本两处 = 2.4.37",
       "Meta-DGTF-道生三阶模型 · V2.4.37" in ENG_SRC
       and '__version__ = "2.4.37"' in ENG_SRC)
    mut_anchor = FREEZE_ANCHOR.replace(
        '        _ad_align(result, at="final_answer_frozen")\n',
        "        pass\n", 1)
    r1 = _packed("只给最终数字：水的沸点是？", LONG_ANS)
    exec(compile(textwrap.dedent(mut_anchor), str(ENG_PATH), "exec"),
         {"result": r1, "logger": _QuietLogger()})
    ck("C1 变异体：去掉引擎对齐调用 ⇒ 直给题正文未归一（判红）",
       r1["answer_summary"]["answer"] == LONG_ANS
       and "answer_directness" not in r1)
    mut_src = AD_SRC.replace(
        '    if out.get("applied") and out.get("wants_direct"):\n',
        "    if False:\n", 1)
    ck("C2.a 变异体源码改写命中", mut_src != AD_SRC)
    m2 = _load_mod("dgtf_v2437_m2", AD_PATH, mut_src)
    r2 = _packed("只给最终数字：水的沸点是？", LONG_ANS)
    m2.align_final(r2)
    ck("C2.b 变异体：去掉直给改写分支 ⇒ 正文仍是长答案（判红）",
       r2["answer_summary"]["answer"] == LONG_ANS)
    mut_src3 = AD_SRC.replace('            result["answer_full"] = ans\n', "", 1)
    ck("C3.a 变异体源码改写命中", mut_src3 != AD_SRC)
    m3 = _load_mod("dgtf_v2437_m3", AD_PATH, mut_src3)
    r3 = _packed("只给最终数字：水的沸点是？", LONG_ANS)
    m3.align_final(r3)
    ck("C3.b 变异体：不留原文 ⇒ answer_full 缺失（判红）",
       "answer_full" not in r3)


if __name__ == "__main__":
    group_a()
    group_b()
    group_c()
    print("%d / %d" % (len(P), len(F)))
    print("PASS" if not F else "FAIL: " + ", ".join(F))
    raise SystemExit(0 if not F else 1)
