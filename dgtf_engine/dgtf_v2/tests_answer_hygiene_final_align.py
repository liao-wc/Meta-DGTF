# -*- coding: utf-8 -*-
"""V2.4.35 判据：最终答案冻结后重算卫生门读数。

真跑证据（V2.4.30，outputs/20261228_034718_天空为什么是蓝色的.packed.json、
outputs/20261228_040355_水的沸点是多少摄氏度.packed.json）：
- answer_summary.answer 681 字 / 155 字完整中文回答；
- 但 answer_hygiene.language.answer_script.han=0、chars=11312 / 9465
  ——打包期 guard(packed, _ans0) 时 _ans0 为空，后续答案落盘未重算。

覆盖：
  A：refresh_final 纯函数（最终正文 / 旧标记清零 / 新违规拦截 / 不复活 ready）
  B：真实 V2.4.35 引擎冻结处接线（_EXEC 实跑引擎代码块）
  C：版本、接线与 3 个变异体判红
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


HYG_PATH = HERE / "answer_hygiene.py"
ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.35.py"
HYG_SRC = HYG_PATH.read_text(encoding="utf-8")
ENG_SRC = ENG_PATH.read_text(encoding="utf-8")


def _load_mod(path, name, src):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(path)
    sys.modules[name] = mod
    exec(compile(src, str(path), "exec"), mod.__dict__)
    return mod


HYG = _load_mod(HYG_PATH, "dgtf_v2435_hyg", HYG_SRC)

FREEZE_ANCHOR = """    try:
        from dgtf_v2.answer_gates import align_final_answer as _ag_align
        _ag_align(result, at="final_answer_frozen", logger=logger)
    except Exception as _ag_fge:  # noqa: BLE001
        logger.warning("答案门最终对齐失败（不阻断）：%s", _ag_fge)
    # ★ [V2.4.35] 卫生门最终对齐：打包期 guard 用的是尚未定型的 _ans0；
    #   停止点答案 / 答案段装配 / 外部回退补出正文后，answer_hygiene 的
    #   language.answer_script 与 markers/self_defeat 仍指向旧文本
    #   （真跑 20261228_034718 中文答案 681 字却记 han=0）。此处统一重算。
    try:
        from dgtf_v2.answer_hygiene import refresh_final as _hyg_align
        _hyg_align(result, at="final_answer_frozen")
    except Exception as _hyg_e:  # noqa: BLE001
        logger.warning("卫生门最终对齐失败（不阻断）：%s", _hyg_e)
"""


class _QuietLogger:
    def warning(self, *a, **k):
        pass


def _packed(answer="", question="天空为什么是蓝色的？", views=None):
    asum = {"answer": answer}
    return {"question": question,
            "answer_summary": asum,
            "quality": {"answer_summary": asum},
            "views": views if views is not None else {"0": {"rendered": "过程读数"}},
            "decision_trace": {"answer_ready": False}}


def group_a():
    # A1：最终中文答案落盘后，语言读数来自最终正文
    p = _packed(answer="天空呈蓝色是因为瑞利散射，短波蓝光被空气分子更强地散射。")
    rep = HYG.refresh_final(p)
    han = rep["language"]["answer_script"]["han"]
    ck("A1 最终中文答案的 han > 0（修真跑 han=0）",
       han >= 20 and rep["answer_chars"] == len(p["answer_summary"]["answer"]),
       str(rep.get("language")))
    ck("A2 字数对账：chars == answer_chars + 1 + views_chars",
       rep["chars"] == rep["answer_chars"] + 1 + rep["views_chars"]
       and rep["views_chars"] > 0
       and len(rep["answer_sha"]) == 16
       and rep["refreshed_at"] == "final_answer_frozen", str(rep))
    ck("A3 卫生门读数写回 packed.answer_hygiene 且与返回一致",
       p["answer_hygiene"] is rep and rep["clean"] is True)

    # A4：打包期旧答案含泄漏标记，最终正文干净 ⇒ 旧标记不再残留
    p_old = _packed(answer="干净最终答案。")
    HYG.guard(p_old, "旧文本 ===WEB-NEED=== 需要联网")
    assert p_old["answer_hygiene"]["markers"]
    rep_old = HYG.refresh_final(p_old)
    ck("A4 旧文本标记不残留到最终读数",
       rep_old["markers"] == [] and rep_old["clean"] is True
       and rep_old["answer_chars"] == len("干净最终答案。"), str(rep_old))

    # A5：最终正文含模板泄漏标记 ⇒ 检出并降级 ready
    p_bad = _packed(answer="结论待定 ===WEB-NEED=== 请联网")
    p_bad["decision_trace"]["answer_ready"] = True
    rep_bad = HYG.refresh_final(p_bad)
    ck("A5 最终正文含泄漏标记 ⇒ 检出且打掉 ready",
       rep_bad["markers"] == ["===WEB-NEED==="]
       and p_bad["decision_trace"]["answer_ready"] is False
       and p_bad["decision_trace"]["raw_answer_ready"] is True, str(rep_bad))

    # A6：中文题被日文主导 ⇒ 语言守卫打掉 ready
    p_jp = _packed(answer="これはskyの理由でございます。" * 4,
                   question="天空为什么是蓝色的？")
    p_jp["decision_trace"]["answer_ready"] = True
    rep_jp = HYG.refresh_final(p_jp)
    ck("A6 最终答案语言不符 ⇒ mismatch 且打掉 ready",
       bool(rep_jp["language"]["mismatch"])
       and p_jp["decision_trace"]["answer_ready"] is False, str(rep_jp))

    # A7：不复活打包期已撤销的 ready
    p_down = _packed(answer="干净中文答案。")
    p_down["decision_trace"]["answer_ready"] = False
    HYG.refresh_final(p_down)
    ck("A7 干净最终答案不复活打包期已撤销的 ready",
       p_down["decision_trace"]["answer_ready"] is False)
    ck("A8 非 dict / 无 answer_summary 不炸",
       HYG.refresh_final("bad") == {}
       and HYG.refresh_final({"question": "Q"}).get("answer_chars") == 0)


def group_b():
    # 直接执行真实引擎的答案冻结块，验证接线不是纸面声明
    ck("B1 引擎含唯一答案冻结卫生门对齐块",
       ENG_SRC.count(FREEZE_ANCHOR) == 1)
    ns = {"result": _packed(answer="瑞利散射使短波蓝光向各方向更强地散射，所以天空是蓝色的。"),
          "logger": _QuietLogger()}
    exec(compile(textwrap.dedent(FREEZE_ANCHOR), str(ENG_PATH), "exec"), ns)
    r = ns["result"]
    h = r["answer_hygiene"]
    ck("B2 引擎冻结块实跑：最终正文 han > 0 且 answer_chars 对齐",
       h["language"]["answer_script"]["han"] > 20
       and h["answer_chars"] == len(r["answer_summary"]["answer"])
       and h["refreshed_at"] == "final_answer_frozen", str(h))


def group_c():
    ck("C0 版本两处 = 2.4.35",
       "Meta-DGTF-道生三阶模型 · V2.4.35" in ENG_SRC
       and '__version__ = "2.4.35"' in ENG_SRC)
    ck("C1 answer_hygiene 暴露唯一 refresh_final",
       HYG_SRC.count("def refresh_final(") == 1
       and ENG_SRC.count("refresh_final") == 1)
    # M1：引擎删掉卫生门对齐 ⇒ 判红（行为变异体）
    m1_anchor = FREEZE_ANCHOR.replace(
        "        _hyg_align(result, at=\"final_answer_frozen\")\n", "", 1)
    ns1 = {"result": _packed(answer="瑞利散射使天空呈蓝色。"),
           "logger": _QuietLogger()}
    exec(compile(textwrap.dedent(m1_anchor), str(ENG_PATH), "exec"), ns1)
    ck("C2 变异体：去掉引擎对齐调用 ⇒ 冻结块不写卫生门",
       "answer_hygiene" not in ns1["result"])
    # M2：refresh_final 仍用空文本 guard ⇒ han=0 判红
    mut2 = HYG_SRC.replace("    rep = guard(packed, ans)\n",
                           "    rep = guard(packed, \"\")\n", 1)
    m_hyg2 = _load_mod(HYG_PATH, "dgtf_v2435_m2", mut2)
    r2 = m_hyg2.refresh_final(_packed(answer="瑞利散射使天空呈蓝色。"))
    ck("C3 变异体：guard 仍吃空文本 ⇒ han=0 判红",
       r2["language"]["answer_script"]["han"] == 0)
    # M3：answer_chars 误记 views 长度 ⇒ 判红
    mut3 = HYG_SRC.replace('    rep["answer_chars"] = len(ans)\n',
                           '    rep["answer_chars"] = len(views_txt)\n', 1)
    m_hyg3 = _load_mod(HYG_PATH, "dgtf_v2435_m3", mut3)
    r3 = m_hyg3.refresh_final(_packed(answer="瑞利散射使天空呈蓝色。"))
    ck("C4 变异体：answer_chars 改用 views 长度 ⇒ 判红",
       r3["answer_chars"] != len("瑞利散射使天空呈蓝色。"))


if __name__ == "__main__":
    group_a()
    group_b()
    group_c()
    print("%d / %d" % (len(P), len(F)))
    print("PASS" if not F else "FAIL: " + ", ".join(F))
    raise SystemExit(0 if not F else 1)
