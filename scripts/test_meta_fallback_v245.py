# -*- coding: utf-8 -*-
"""V2.4.5 判据：补刀 text「非空但复述 target」视同未交代，必须重问。

继承 V2.4.4 四组链（A-E），新增 F 组零信息量链；用 V2.4.4 作变异体，
证明 F 组确实有牙。全程真调 DGTF._probe_meta，不扫源码关键字。
"""
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
ENG = ROOT / "dgtf_engine" / "dgtf_v2" / "engine"
sys.path.insert(0, str(ENG))

PASS = 0
FAIL = 0


def ck(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print("PASS %s" % name)
    else:
        FAIL += 1
        print("FAIL %s :: %s" % (name, detail))


def load(tag, path):
    spec = importlib.util.spec_from_file_location(tag, str(path))
    m = importlib.util.module_from_spec(spec)
    sys.modules[tag] = m
    spec.loader.exec_module(m)
    return m


class FakeLLM:
    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def call(self, system, user, temp, n, json_mode=False,
             stage=None, cost_stage=None):
        self.calls.append({"system": system, "user": user,
                           "stage": stage, "cost_stage": cost_stage})
        return self.replies.pop(0) if self.replies else "{}"

    def parse_json(self, raw):
        try:
            return json.loads(raw)
        except Exception:
            return {}


MAIN_EMPTY = json.dumps({"probes": [], "engagements": [],
                         "suspensions": []}, ensure_ascii=False)
FB_GOOD = json.dumps({"decisions": [
    {"tension_id": "t_001", "action": "adjudicate",
     "text": "缺判据X，暂不能裁"}]}, ensure_ascii=False)
FB_EMPTY = json.dumps({"decisions": [
    {"tension_id": "t_001", "action": "adjudicate", "text": ""}]},
    ensure_ascii=False)
# ★ 零信息量：text 原样复述 target（深验真实产物形态）
FB_PARROT = json.dumps({"decisions": [
    {"tension_id": "t_001", "action": "adjudicate", "text": "张力一"}]},
    ensure_ascii=False)
RETRY_GOOD = json.dumps({"decisions": [
    {"tension_id": "t_001", "action": "adjudicate",
     "text": "缺判据Y，需补证据"}]}, ensure_ascii=False)
RETRY_PARROT = json.dumps({"decisions": [
    {"tension_id": "t_001", "action": "adjudicate", "text": "张力一"}]},
    ensure_ascii=False)
RETRY_EMPTY = json.dumps({"decisions": []}, ensure_ascii=False)

BAD_TEXT = ("补刀阶段未给理由", "（补刀：判为可裁决）")
HARNESS_CFG = {"api": {"thinking": {"stages": {"probe_meta": 1}}}}
TID = "t_001"


def harness(mod, replies, last):
    llm = FakeLLM(replies)
    self = SimpleNamespace(
        config=HARNESS_CFG, llm=llm, vp=lambda *a, **k: None,
        phase=SimpleNamespace(probe_focus=""),
        _target_text=lambda v, i: "",
        _self_block=lambda: "",
        _e6_note_stop=lambda *a, **k: None,
    )
    view = SimpleNamespace(
        anchor="Q", amps=[], threads=[], errors=[],
        engagements=[], suspensions=[],
        reconfirmations=[], revocations=[],
        idle=False, no_probe_reason="")
    t = [{"id": TID, "target": "张力一", "status": "active",
          "quadrant": "q1"}]
    inp = SimpleNamespace(
        entry="all",
        upstream_views=[SimpleNamespace(entry="both", duel_suspensions=t)],
        upstream_pools=[SimpleNamespace(duel_suspensions=t)],
        is_last_round=last)
    pool = SimpleNamespace(probes=[], suspensions=[])
    mod.DGTF._probe_meta(self, view, inp, pool)
    return self, view, llm


def texts_of(view):
    return [str(e.get("how") or "") for e in view.engagements] + \
           [str(s.get("reason") or "") for s in view.suspensions]


def main():
    print("== V2.4.5 补刀零信息量判据 ==")
    m45 = load("eng245_meta_fallback", ENG / "Meta-DGTF-V2.4.5.py")
    ck("V0 版本号 = 2.4.5", getattr(m45, "__version__", "") == "2.4.5",
       getattr(m45, "__version__", None))

    # --- 继承 V2.4.4：末圈门 / 真理由 / 空 text 重问 / 丢弃留痕 ---
    _, v, llm = harness(m45, [MAIN_EMPTY, FB_GOOD], last=False)
    ck("A1 非末圈不补刀", len(llm.calls) == 1, "calls=%d" % len(llm.calls))
    ck("A2 非末圈无裁决/悬置", not v.engagements and not v.suspensions,
       texts_of(v))

    _, v, llm = harness(m45, [MAIN_EMPTY, FB_GOOD], last=True)
    ck("B1 末圈触发补刀", len(llm.calls) == 2, "calls=%d" % len(llm.calls))
    ck("B2 采用模型真实理由", v.engagements and
       v.engagements[0].get("how") == "缺判据X，暂不能裁", texts_of(v))

    _, v, llm = harness(m45, [MAIN_EMPTY, FB_EMPTY, RETRY_GOOD], last=True)
    ck("C1 空 text 触发重问", len(llm.calls) == 3, "calls=%d" % len(llm.calls))
    ck("C2 重问理由被采用", v.engagements and
       v.engagements[0].get("how") == "缺判据Y，需补证据", texts_of(v))
    ck("C3 无兜底文案", not any(b in t for t in texts_of(v) for b in BAD_TEXT),
       texts_of(v))

    _, v, llm = harness(m45, [MAIN_EMPTY, FB_EMPTY, RETRY_EMPTY], last=True)
    ck("D1 两次都空不产裁决/悬置", not v.engagements and not v.suspensions,
       texts_of(v))
    ck("D2 两次都空留痕", any("两次未给 text" in str(x) for x in v.errors),
       v.errors)

    try:
        ck("E1 空配置 _thinking_stage 安全",
           m45._thinking_stage({}, "probe_meta") is None, "抛异常或非空")
    except Exception as _e:  # noqa: BLE001
        ck("E1 空配置 _thinking_stage 安全", False, repr(_e))

    # --- 新增 F：复述 target = 零信息量 ---
    _, v, llm = harness(m45, [MAIN_EMPTY, FB_PARROT, RETRY_GOOD], last=True)
    ck("F1 text 复述 target 触发重问", len(llm.calls) == 3,
       "calls=%d" % len(llm.calls))
    ck("F2 重问真实理由被采用", v.engagements and
       v.engagements[0].get("how") == "缺判据Y，需补证据", texts_of(v))
    ck("F3 复述文案未混入产物",
       not any(t == "张力一" for t in texts_of(v)), texts_of(v))
    ck("F4 主调用明令禁止复述",
       "不许复述张力本身" in llm.calls[1]["system"] or
       "不许复述张力本身" in llm.calls[1]["user"],
       llm.calls[1]["user"][:160])
    ck("F5 重问 prompt 明令禁止复述",
       len(llm.calls) > 2 and "严禁把张力原文再抄一遍" in llm.calls[2]["system"],
       "重问 prompt 缺禁止复述")

    _, v, llm = harness(m45, [MAIN_EMPTY, FB_PARROT, RETRY_PARROT], last=True)
    ck("F6 两次都复述 ⇒ 丢弃", not v.engagements and not v.suspensions,
       texts_of(v))
    ck("F7 两次都复述留痕",
       any("两次未给 text" in str(x) for x in v.errors), v.errors)

    # --- 变异体：V2.4.4 对复述不设防 ---
    m44 = load("eng244_meta_fallback_MUT", ENG / "Meta-DGTF-V2.4.4.py")
    _, v44, llm44 = harness(m44, [MAIN_EMPTY, FB_PARROT], last=True)
    ck("M1 变异体：V2.4.4 不重问复述（证明 F1 有牙）",
       len(llm44.calls) == 2 and any(t == "张力一" for t in texts_of(v44)),
       "calls=%d texts=%s" % (len(llm44.calls), texts_of(v44)))
    # 兜底文案是 V2.4.3 的缺陷，V2.4.4/5 都已修 ⇒ 用 V2.4.3 做变异体
    m43 = load("eng243_meta_fallback_MUT", ENG / "Meta-DGTF-V2.4.3.py")
    _, v43, _ = harness(m43, [MAIN_EMPTY, FB_EMPTY], last=True)
    ck("M2 变异体：V2.4.3 空 text 落兜底（继承链有牙）",
       any(b in t for t in texts_of(v43) for b in BAD_TEXT),
       texts_of(v43))

    print("TOTAL PASS %d / FAIL %d" % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
