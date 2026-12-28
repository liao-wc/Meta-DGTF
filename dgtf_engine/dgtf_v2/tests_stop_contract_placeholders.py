# -*- coding: utf-8 -*-
"""V2.4.36 判据：停止点契约占位词不得拼进最终答案正文。

真跑证据（outputs/20261228_034718_天空为什么是蓝色的.packed.json）：
- answer_contract = {"tension": "low", "residual_risk": "none",
                     "falsifier": "如果天空是其他颜色..."}
- answer_summary.answer 尾部被原样拼上
  「保留的张力/未判定：low\n残余风险：none」。
  20261228_040355 也有「保留的张力/未判定：无\n残余风险：无」。

覆盖：
  A：sanitize_contract 纯函数（占位词识别 / 具体句子保留 / 留痕）
  B：真实 _apply 与 synthesize 入口（正文无占位词 / 回归守卫）
  C：版本锚点与 3 个变异体判红
"""
from __future__ import annotations

import importlib.util
import sys
import types
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


AAS_PATH = HERE / "answer_at_stop.py"
ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.36.py"
AAS_SRC = AAS_PATH.read_text(encoding="utf-8")
ENG_SRC = ENG_PATH.read_text(encoding="utf-8")


def _load_mod(name, path, src):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(path)
    sys.modules[name] = mod
    exec(compile(src, str(path), "exec"), mod.__dict__)
    return mod


AAS = _load_mod("dgtf_v2436_aas", AAS_PATH, AAS_SRC)

REAL_CONTRACT = {
    "tension": "low",
    "residual_risk": "none",
    "falsifier": "如果天空是其他颜色（如红色或绿色），则瑞利散射理论或大气成分假设不成立。",
}


def _result():
    return {"question": "天空为什么是蓝色的？",
            "answer_summary": {"answer": ""},
            "quality": {}, "views": {}}


def group_a():
    clean, dropped = AAS.sanitize_contract(REAL_CONTRACT)
    ck("A1 真跑 low/none 被清空，具体证伪条件保留",
       clean["tension"] == "" and clean["residual_risk"] == ""
       and clean["falsifier"] == REAL_CONTRACT["falsifier"]
       and {x["field"] for x in dropped} == {"tension", "residual_risk"},
       str((clean, dropped)))
    c2, d2 = AAS.sanitize_contract({"tension": "无", "residual_risk": "不适用",
                                    "falsifier": "无"})
    ck("A2 中文占位词清空",
       c2 == {"tension": "", "residual_risk": "", "falsifier": ""}
       and len(d2) == 3, str((c2, d2)))
    c3, _ = AAS.sanitize_contract({"tension": " None. ", "residual_risk": "N/A",
                                   "falsifier": "  -  "})
    ck("A3 大小写/标点/短横占位词清空",
       all(v == "" for v in c3.values()), str(c3))
    c4, d4 = AAS.sanitize_contract({"tension": "瑞利散射与臭氧吸收的解释仍有张力",
                                    "residual_risk": "未引用实测光谱数据",
                                    "falsifier": "低气压下若蓝色显著减弱则假设需修正"})
    ck("A4 具体句子（含「低」字）一字不改",
       c4 == {"tension": "瑞利散射与臭氧吸收的解释仍有张力",
              "residual_risk": "未引用实测光谱数据",
              "falsifier": "低气压下若蓝色显著减弱则假设需修正"}
       and d4 == [], str((c4, d4)))
    c5, d5 = AAS.sanitize_contract("not a dict")
    ck("A5 非 dict 契约不炸", c5 == {"tension": "", "residual_risk": "",
                                   "falsifier": ""} and d5 == [])


def group_b():
    r = _result()
    AAS._apply(r, "天空呈现蓝色主要是因为瑞利散射。", "native_at_stop", REAL_CONTRACT)
    ans = r["answer_summary"]["answer"]
    ck("B1 真跑复现：正文无「：low / ：none」占位词",
       "：low" not in ans and "：none" not in ans
       and "证伪条件：如果天空是其他颜色" in ans, ans[-160:])
    ck("B2 落盘契约已清洗且保留 dropped 留痕",
       r["answer_summary"]["answer_contract"]["tension"] == ""
       and r["answer_summary"]["answer_contract"]["residual_risk"] == ""
       and r["answer_contract"] is r["answer_summary"]["answer_contract"]
       and len(r["answer_summary"]["answer_contract_dropped"]) == 2,
       str(r["answer_summary"].get("answer_contract_dropped")))

    r2 = _result()
    AAS._apply(r2, "纯正文答案。", "native_at_stop",
               {"tension": "low", "residual_risk": "无", "falsifier": "-"})
    ck("B3 全占位词 ⇒ 不追加任何后缀",
       r2["answer_summary"]["answer"] == "纯正文答案。",
       r2["answer_summary"]["answer"])

    r3 = _result()
    AAS._apply(r3, "纯正文答案。", "native_at_stop",
               {"tension": "解释模型存在分歧", "residual_risk": "未核对实测光谱",
                "falsifier": "若光谱与预测不符则推翻"})
    ck("B4 具体契约仍逐字追加（回归守卫）",
       "保留的张力/未判定：解释模型存在分歧" in r3["answer_summary"]["answer"]
       and "残余风险：未核对实测光谱" in r3["answer_summary"]["answer"]
       and "证伪条件：若光谱与预测不符则推翻" in r3["answer_summary"]["answer"])

    # synthesize 真实入口：_call 返回真跑同款占位词契约
    old_call, old_env = AAS._call, AAS._load_env
    AAS._load_env = lambda: None
    try:
        AAS._call = lambda *x: (
            '{"answer":"天空是蓝色因为瑞利散射。","tension":"low",'
            '"residual_risk":"none","falsifier":"若天空变红则推翻"}', None)
        r4 = _result()
        out = AAS.synthesize(r4)
        a4 = r4["answer_summary"]["answer"]
        ck("B5 synthesize 真实入口 ⇒ 正文不含 low/none 且留痕",
           out.get("ok") and "：low" not in a4 and "：none" not in a4
           and "证伪条件：若天空变红则推翻" in a4
           and r4["answer_summary"].get("answer_contract_dropped"), a4[-160:])
    finally:
        AAS._call, AAS._load_env = old_call, old_env

    ck("B6 SYSTEM 明确禁止等级/占位词且 schema required 未退化",
       "禁止填 low / none / 无 / 不适用" in AAS.SYSTEM
       and '"required": ["answer", "tension",\n                                                                "residual_risk", "falsifier"]' in AAS_SRC)


def group_c():
    ck("C0 版本两处 = 2.4.36",
       "Meta-DGTF-道生三阶模型 · V2.4.36" in ENG_SRC
       and '__version__ = "2.4.36"' in ENG_SRC)
    # M1：_apply 不再清洗契约
    m1 = _load_mod("dgtf_v2436_m1", AAS_PATH,
                   AAS_SRC.replace(
                       "    contract, _dropped = sanitize_contract(contract)\n",
                       "    _dropped = []\n", 1))
    r1 = _result()
    m1._apply(r1, "天空呈蓝色是因为瑞利散射。", "native_at_stop", REAL_CONTRACT)
    ck("C1 变异体：_apply 跳过清洗 ⇒ low/none 重新进正文（判红）",
       "：low" in r1["answer_summary"]["answer"]
       and "：none" in r1["answer_summary"]["answer"])
    # M2：占位词表清空
    mut2 = AAS_SRC.replace(
        '_CONTRACT_PLACEHOLDERS = frozenset({\n'
        '    "", "无", "没有", "暂无", "未知", "不适用", "不涉及", "无张力", "无风险",\n'
        '    "无未判定", "none", "null", "nil", "n/a", "na", "not applicable",\n'
        '    "low", "medium", "high", "0", "-", "--", "—",\n'
        '})',
        '_CONTRACT_PLACEHOLDERS = frozenset({"__never__"})', 1)
    assert mut2 != AAS_SRC
    m2 = _load_mod("dgtf_v2436_m2", AAS_PATH, mut2)
    c2, _ = m2.sanitize_contract(REAL_CONTRACT)
    ck("C2 变异体：占位词表失效 ⇒ low/none 不清空（判红）",
       c2["tension"] == "low" and c2["residual_risk"] == "none")
    # M3：去掉 dropped 留痕
    m3 = _load_mod("dgtf_v2436_m3", AAS_PATH,
                   AAS_SRC.replace('    if _dropped:\n'
                                   '        asum["answer_contract_dropped"] = _dropped\n',
                                   '', 1))
    r3 = _result()
    m3._apply(r3, "天空呈蓝色是因为瑞利散射。", "native_at_stop", REAL_CONTRACT)
    ck("C3 变异体：不清 dropped 留痕 ⇒ 清理不可审计（判红）",
       "answer_contract_dropped" not in r3["answer_summary"])


if __name__ == "__main__":
    group_a()
    group_b()
    group_c()
    print("%d / %d" % (len(P), len(F)))
    print("PASS" if not F else "FAIL: " + ", ".join(F))
    raise SystemExit(0 if not F else 1)
