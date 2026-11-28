# -*- coding: utf-8 -*-
"""V2.4.4 元层补刀判据：末圈触发 / text 必填重问 / 无兜底冒充理由。

判据不是读源码关键字，而是**直接调用新引擎 DGTF._probe_meta 真函数**，
用可控假 LLM 驱动四条链；再用 V2.4.3 做变异体，证明判据确实有牙。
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
RETRY_GOOD = json.dumps({"decisions": [
    {"tension_id": "t_001", "action": "adjudicate",
     "text": "缺判据Y，需补证据"}]}, ensure_ascii=False)
RETRY_EMPTY = json.dumps({"decisions": []}, ensure_ascii=False)

BAD_TEXT = ("补刀阶段未给理由", "（补刀：判为可裁决）")


# 让 V2.4.3 变异体也能走到补刀：给它一份 minimal 合法 stages 配置，
# 否则老引擎会在 _thinking_stage 的 None 迭代 bug 上提前崩，变异体失去意义。
HARNESS_CFG = {"api": {"thinking": {"stages": {"probe_meta": 1}}}}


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
    t = [{"id": "t_001", "target": "张力一", "status": "active",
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
    print("== V2.4.4 元层补刀判据 ==")
    m44 = load("eng244_meta_fallback", ENG / "Meta-DGTF-V2.4.4.py")
    ck("V0 版本号 = 2.4.4", getattr(m44, "__version__", "") == "2.4.4",
       getattr(m44, "__version__", None))

    # --- ① 末圈门：非末圈只许主调用一次，不许补刀 ---
    _, v, llm = harness(m44, [MAIN_EMPTY, FB_GOOD], last=False)
    ck("A1 非末圈不补刀（调用数=1）", len(llm.calls) == 1,
       "calls=%d" % len(llm.calls))
    ck("A2 非末圈无裁决/悬置", not v.engagements and not v.suspensions,
       texts_of(v))

    # --- ② 末圈触发：主调用空产出 + 有张力 ⇒ 补刀 ---
    _, v, llm = harness(m44, [MAIN_EMPTY, FB_GOOD], last=True)
    ck("B1 末圈触发补刀（调用数=2）", len(llm.calls) == 2,
       "calls=%d" % len(llm.calls))
    ck("B2 补刀产出 engagement", len(v.engagements) == 1,
       texts_of(v))
    ck("B3 理由来自模型而非兜底", v.engagements and
       v.engagements[0].get("how") == "缺判据X，暂不能裁",
       texts_of(v))
    ck("B4 补刀 prompt 保留「缺判据也算裁决」语义",
       len(llm.calls) > 1 and "缺判据" in llm.calls[1]["system"],
       llm.calls[1]["system"][:120] if len(llm.calls) > 1 else "无第二次调用")

    # --- ③ 空 text ⇒ 针对性重问一次，用重问的 text ---
    _, v, llm = harness(m44, [MAIN_EMPTY, FB_EMPTY, RETRY_GOOD], last=True)
    ck("C1 空 text 触发重问（调用数=3）", len(llm.calls) == 3,
       "calls=%d" % len(llm.calls))
    ck("C2 重问理由被采用", v.engagements and
       v.engagements[0].get("how") == "缺判据Y，需补证据",
       texts_of(v))
    ck("C3 重问只问缺 text 的编号", len(llm.calls) > 2 and
       "t_001" in llm.calls[2]["user"], "重问 user 缺编号")
    ck("C4 无兜底文案混入", not any(b in t for t in texts_of(v) for b in BAD_TEXT),
       texts_of(v))
    ck("C5 重问成功不留丢弃痕迹", not any("两次未给 text" in str(x)
                                    for x in v.errors), v.errors)

    # --- ④ 两次都空 ⇒ 丢弃 + 留痕，绝不造理由 ---
    _, v, llm = harness(m44, [MAIN_EMPTY, FB_EMPTY, RETRY_EMPTY], last=True)
    ck("D1 两次都空仍调用三次", len(llm.calls) == 3,
       "calls=%d" % len(llm.calls))
    ck("D2 两次都空不产裁决/悬置", not v.engagements and not v.suspensions,
       texts_of(v))
    ck("D3 两次都空留痕到 errors",
       any("两次未给 text" in str(x) for x in v.errors), v.errors)
    ck("D4 无兜底文案", not any(b in t for t in texts_of(v) for b in BAD_TEXT),
       texts_of(v))

    # --- ⑤ _thinking_stage 空配置：or 优先级 bug ---
    try:
        _r = m44._thinking_stage({}, "probe_meta")
        ck("E1 空配置不抛 TypeError 且返回 None", _r is None,
           "return=%r" % (_r,))
    except Exception as _e:  # noqa: BLE001
        ck("E1 空配置不抛 TypeError 且返回 None", False, repr(_e))

    # --- 变异体：V2.4.3 必须同时踩中三个已修缺口 ---
    m43 = load("eng243_meta_fallback_MUT", ENG / "Meta-DGTF-V2.4.3.py")
    _, v43, llm43 = harness(m43, [MAIN_EMPTY, FB_GOOD], last=False)
    ck("M1 变异体：V2.4.3 非末圈仍补刀（证明 A1 有牙）",
       len(llm43.calls) >= 2, "calls=%d" % len(llm43.calls))
    _, v43b, _ = harness(m43, [MAIN_EMPTY, FB_EMPTY], last=True)
    ck("M2 变异体：V2.4.3 空 text 落兜底（证明 C4 有牙）",
       any(b in t for t in texts_of(v43b) for b in BAD_TEXT),
       texts_of(v43b))
    try:
        m43._thinking_stage({}, "probe_meta")
        ck("M3 变异体：V2.4.3 空配置抛 TypeError（证明 E1 有牙）",
           False, "老引擎未抛，判据无牙")
    except TypeError:
        ck("M3 变异体：V2.4.3 空配置抛 TypeError（证明 E1 有牙）",
           True, "")

    print("TOTAL PASS %d / FAIL %d" % (PASS, FAIL))
    return 1 if FAIL else 0


if __name__ == "__main__":
    sys.exit(main())
