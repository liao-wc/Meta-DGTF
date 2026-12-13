# -*- coding: utf-8 -*-
"""四层契约硬闸判据（contracts.validate_result / legal_actions）。

为什么重要：`validate_result` 是执行面的**唯一硬闸**，它守着项目的三条红线：
  · 0 层（修行·发散）不许给答案/决策 —— 只发散不收敛
  · both 层（对撞·辩证）不许删败方 —— 失败与悬置必须全留痕
  · 1 层三态标签必须合法、decidable 必须带引用 —— 缺项写 undecided 不冒充
  · all 层（元·闭合）必须显式写 not_do / residual_risks / provenance —— 全留痕
这个闸此前零判据：const 被改松、分支被删，架构约束就静默失效。

覆盖：
  A entry 不符 / B 缺输出 / C 越权输出 forbidden
  D 0 层给答案 / E 0 层 aspect_map 空
  F 1 层 decidable 无 citations / G 1 层非法标签 / H 1 层 coverage 越界
  I both 层缺 defeated（删败方）/ J both 层缺 synthesis
  K all 层缺 not_do / L all 层缺 residual_risks / M all 层动作缺字段
  N 四层各自合法产物**不**误判（防过度拦截）
  O legal_actions：0 层未跑 ⇒ 1 层不可选
  P legal_actions：0/1 未 done ⇒ both 不可选
  Q legal_actions：预算耗尽 ⇒ 不可选
  R 变异体：清空 0 层 forbidden ⇒ D 不再判违规（证明常量真参与判定）
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
from dgtf_v2 import contracts as C  # noqa: E402


def mk(entry, artifacts):
    return C.LayerResult(entry=entry, artifacts=artifacts,
                         state=C.LayerState(entry), calls=0, tokens=0)


def violates(contract_key, artifacts, entry=None):
    """返回 True = 被判违规。"""
    try:
        C.validate_result(C.LAYER_CONTRACTS[contract_key], mk(entry or contract_key, artifacts))
        return False
    except C.ContractViolation:
        return True


def valid_0():
    return {"aspect_map": ["a1", "a2"], "suspensions": [], "probe_queue": [],
            "novelty_curve": [0.1]}


def valid_1():
    return {"answer_set": [{"label": "decidable", "citations": ["c1"]}],
            "abstentions": [], "coverage": 0.8, "citations": ["c1"], "debt_set": []}


def valid_both():
    return {"synthesis": "s", "argument_graph": {"defeated": [], "undecided": []},
            "tension_set": [], "defeated_claims": []}


def valid_all():
    return {"decision": "d",
            "actions": [{"owner": "o", "deadline": "t", "acceptance": "a", "rollback": "r"}],
            "not_do": ["x"], "residual_risks": ["y"], "provenance": ["p"], "confidence": 0.7}


def main() -> int:
    checks = []

    def ck(name, cond, detail=""):
        checks.append((bool(cond), name, detail))

    # A 四层合法产物不误判（先立基线，否则后面全不可信）
    ck("N1 0 层合法不误判", not violates("0", valid_0()))
    ck("N2 1 层合法不误判", not violates("1", valid_1()))
    ck("N3 both 层合法不误判", not violates("both", valid_both()))
    ck("N4 all 层合法不误判", not violates("all", valid_all()))

    # A entry 不符
    ck("A entry 不符判违规", violates("0", valid_0(), entry="1"))

    # B 缺输出
    v = dict(valid_1()); v.pop("coverage")
    ck("B 缺输出判违规", violates("1", v))

    # C 越权输出
    v = dict(valid_0()); v["decision"] = "x"
    ck("C 越权输出判违规", violates("0", v))

    # D 0 层给答案（核心红线）
    v = dict(valid_0()); v["answer"] = "直接给答案"
    ck("D 0 层给答案判违规", violates("0", v))

    # E 0 层 aspect_map 空
    v = dict(valid_0()); v["aspect_map"] = []
    ck("E 0 层 aspect_map 空判违规", violates("0", v))

    # F 1 层 decidable 无 citations
    v = dict(valid_1()); v["answer_set"] = [{"label": "decidable"}]
    ck("F 1 层 decidable 无引用判违规", violates("1", v))

    # G 1 层非法标签
    v = dict(valid_1()); v["answer_set"] = [{"label": "肯定对"}]
    ck("G 1 层非法三态标签判违规", violates("1", v))

    # H 1 层 coverage 越界
    v = dict(valid_1()); v["coverage"] = 1.5
    ck("H 1 层 coverage 越界判违规", violates("1", v))

    # I both 层删败方（核心红线）
    v = dict(valid_both()); v["argument_graph"] = {"undecided": []}
    ck("I both 层缺 defeated 判违规", violates("both", v))

    # J both 层缺 synthesis
    v = dict(valid_both()); v.pop("synthesis")
    ck("J both 层缺 synthesis 判违规", violates("both", v))

    # K all 层缺 not_do
    v = dict(valid_all()); v.pop("not_do")
    ck("K all 层缺 not_do 判违规", violates("all", v))

    # L all 层缺 residual_risks
    v = dict(valid_all()); v["residual_risks"] = []
    ck("L all 层缺 residual_risks 判违规", violates("all", v))

    # M all 层动作缺字段
    v = dict(valid_all()); v["actions"] = [{"owner": "o"}]
    ck("M all 层动作缺字段判违规", violates("all", v))

    # O/P/Q legal_actions
    st_idle = {k: C.LayerState(k) for k in C.ENTRY_ORDER}
    acts = C.legal_actions(st_idle, C.Budget(100, 10, 10))
    ck("O 0 层未跑 ⇒ 1 层不可选", ("1", 1) not in acts, str(acts))
    ck("O2 0 层未跑 ⇒ 0 层可选", ("0", 1) in acts, str(acts))
    st0done = {k: C.LayerState(k) for k in C.ENTRY_ORDER}
    st0done["0"] = C.LayerState("0", rounds=1, status="done")
    acts2 = C.legal_actions(st0done, C.Budget(100, 10, 10))
    ck("P 0/1 未 done ⇒ both 不可选", ("both", 1) not in acts2, str(acts2))
    exhausted = C.Budget(0, 0, 0)
    ck("Q 预算耗尽 ⇒ 无可选动作",
       C.legal_actions(st_idle, exhausted) == [], str(C.legal_actions(st_idle, exhausted)))

    # R 变异体：清空 0 层 forbidden ⇒ 只靠常量的越权项不再判违规。
    # ★ 用 closure 不用 answer：0 层的 answer/decision 有**双重保护**
    #   （forbidden 常量 + validate_result 里的硬编码分支），清常量仍被拦，
    #   拿它做变异体证明不了常量起作用。closure/final_claim 只靠常量。
    old = C.LAYER_CONTRACTS["0"].forbidden
    try:
        object.__setattr__(C.LAYER_CONTRACTS["0"], "forbidden", ())
        v = dict(valid_0()); v["closure"] = {"claim": "已闭合"}
        r_after = violates("0", v)
    finally:
        object.__setattr__(C.LAYER_CONTRACTS["0"], "forbidden", old)
    ck("R 变异体：清空 forbidden ⇒ closure 不再判违规（非恒绿）", r_after is False)
    # R2 对照：恢复常量后同样产物必须判违规（证明差异真由常量造成）
    ck("R2 恢复 forbidden ⇒ closure 判违规", violates("0", dict(valid_0(), closure={"c": 1})))

    fail = [x for x in checks if not x[0]]
    for ok, name, detail in checks:
        print(("PASS " if ok else "FAIL ") + name
              + (("  [" + str(detail)[:100] + "]") if detail and not ok else ""))
    print("contracts 硬闸：%d/%d" % (len(checks) - len(fail), len(checks)))
    return 0 if not fail else 1


if __name__ == "__main__":
    raise SystemExit(main())
