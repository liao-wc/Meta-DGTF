# -*- coding: utf-8 -*-
"""V2.4.26 判据：本地 json_repair 适配（json_schema + 关思考 + 预算 + 窗口观测）。

- A：本地 _repair_json 真实调用：schema/关思考/stage/预算/max_tokens/观测
- B：云端路径保持旧形状（json_object、raw[:12000]、不记本地窗口统计）
- C：接线（本地分支在 create 之前；record_actual 接入；版本 2.4.26）
- D：变异体（去掉 schema / 去掉预算截断 / 去掉关思考 / 去掉实测记录）判红
"""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from dgtf_v2 import local_prompt_budget as BUD  # noqa: E402

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


ENG_PATH = HERE / "engine" / "Meta-DGTF-V2.4.26.py"


def _load_engine(name, src=None):
    src = src if src is not None else ENG_PATH.read_text(encoding="utf-8")
    spec = importlib.util.spec_from_file_location(name, ENG_PATH)
    mod = importlib.util.module_from_spec(spec)
    mod.__file__ = str(ENG_PATH)
    sys.modules[name] = mod
    exec(compile(src, str(ENG_PATH), "exec"), mod.__dict__)
    return mod


ENG = _load_engine("dgtf_v2426_repair")


class _FakeOA:
    REC = []
    PT = 5000
    CT = 66

    def __init__(self, *a, **k):
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self._create))

    def _create(self, **kw):
        _FakeOA.REC.append(kw)
        return SimpleNamespace(
            choices=[SimpleNamespace(
                message=SimpleNamespace(content='{"ok": true}'))],
            usage=SimpleNamespace(prompt_tokens=self.PT,
                                  completion_tokens=self.CT,
                                  total_tokens=self.PT + self.CT),
            model="qwen3.6-35b-a3b")


def _mk_llm(eng, base):
    cfg = {"api": {"base_url": base, "key": "local-shim",
                   "default_model": "qwen3.6-35b-a3b",
                   "reasoner_model": "qwen3.6-35b-a3b", "timeout": 30,
                   "thinking": {"default": "disabled", "stages": {}}},
           "output": {}}
    return eng.LLM(cfg)


BROKEN_LONG = '{"a": 1 "x": "' + "水水水" * 7000 + '"}'
BROKEN_SHORT = '{"a": 1 "b": 2}'


def _run_repair(eng, base, raw):
    orig = eng.openai.OpenAI
    old_env = os.environ.get("DGTF_EXTERNAL_AI_CTX")
    _FakeOA.REC.clear()
    eng.openai.OpenAI = _FakeOA
    try:
        os.environ["DGTF_EXTERNAL_AI_CTX"] = "16384"
        llm = _mk_llm(eng, base)
        out = llm._repair_json(raw)
        return out, list(_FakeOA.REC), dict(getattr(llm, "prompt_budget_stats", {}) or {})
    finally:
        eng.openai.OpenAI = orig
        if old_env is None:
            os.environ.pop("DGTF_EXTERNAL_AI_CTX", None)
        else:
            os.environ["DGTF_EXTERNAL_AI_CTX"] = old_env


def _local_repair_ok(eng, raw):
    out, rec, st = _run_repair(eng, "http://127.0.0.1:8080/v1", raw)
    if not rec:
        return False, "no_request"
    kw = rec[-1]
    rf = kw.get("response_format") or {}
    sch = (rf.get("json_schema") or {}).get("schema")
    eb = kw.get("extra_body") or {}
    mx = int(kw.get("max_tokens") or 0)
    cap = BUD.char_budget(ctx=16384, reserve=mx + 512)
    user = kw["messages"][-1]["content"]
    ok = (out == '{"ok": true}'
          and rf.get("type") == "json_schema"
          and (rf.get("json_schema") or {}).get("name") == "dgtf_json_repair"
          and sch == {"type": "object"}
          and (eb.get("chat_template_kwargs") or {}).get("enable_thinking") is False
          and eb.get("thinking") == {"type": "disabled"}
          and eb.get("stage") == "json_repair"
          and len(user) <= cap
          and 256 <= mx <= 16384 // 6
          and st.get("calls") == 1 and st.get("over_calls") == 0
          and st.get("actual_calls") == 1
          and st.get("max_actual_prompt_tokens") == _FakeOA.PT)
    return ok, {"len_user": len(user), "cap": cap, "mx": mx, "st": st,
                "rf": rf.get("type"), "eb": list(eb.keys())}


def group_a():
    ok, info = _local_repair_ok(ENG, BROKEN_LONG)
    ck("A1 本地 json_repair：json_schema + 关思考 + 预算截断 + 观测", ok, info)
    out, rec, st = _run_repair(ENG, "http://127.0.0.1:8080/v1", BROKEN_LONG)
    user = rec[-1]["messages"][-1]["content"]
    ck("A2 超长 raw 被截断（不把 12k 字全发本地）",
       len(user) < len(BROKEN_LONG) and len(user) <= 4400, len(user))
    out2, rec2, st2 = _run_repair(ENG, "http://127.0.0.1:8080/v1", BROKEN_SHORT)
    kw2 = rec2[-1]
    ck("A3 短 raw：max_tokens 退到 512、raw 完整送入",
        kw2.get("max_tokens") == 512
        and BROKEN_SHORT in kw2["messages"][-1]["content"], kw2.get("max_tokens"))
    ck("A4 短 raw 也不超预算且 over_calls=0",
       st2.get("calls") == 1 and st2.get("over_calls") == 0, st2)


def group_b():
    raw = BROKEN_LONG
    out, rec, st = _run_repair(ENG, "https://api.deepseek.com/v1", raw)
    kw = rec[-1]
    ck("B1 云端 json_repair 保持旧形状",
       kw.get("response_format") == {"type": "json_object"}
       and "chat_template_kwargs" not in (kw.get("extra_body") or {})
       and kw.get("max_tokens") == 4000, kw.get("response_format"))
    ck("B2 云端 raw[:12000] + 不记本地窗口统计",
       len(kw["messages"][-1]["content"]) == len("把下面内容修成严格 JSON：\n\n") + 12000
       and not st, (len(kw["messages"][-1]["content"]), st))


def group_c():
    src = ENG_PATH.read_text(encoding="utf-8")
    i_rep = src.find("def _repair_json(self")
    i_loc = src.find('if getattr(self, "_local_endpoint", False):', i_rep)
    i_cr = src.find("resp = self.client.chat.completions.create(", i_rep)
    i_pb = src.find("char_budget as _pb_char_budget", i_rep)
    i_act = src.find("local_prompt_budget import record_actual as _pb_actual", i_rep)
    ck("C1 本地分支在 create 之前且 char_budget 在分支内",
       i_rep < i_loc < i_pb < i_cr, (i_rep, i_loc, i_pb, i_cr))
    ck("C2 json_repair 接入 record_actual（create 之后）", i_act > i_cr)
    ck("C3 版本 2.4.26", '__version__ = "2.4.26"' in src)
    ck("C4 本地分支含 dgtf_json_repair schema",
       '"name": "dgtf_json_repair"' in src[i_rep:i_cr])


def group_d():
    src = ENG_PATH.read_text(encoding="utf-8")
    # D1 直接去掉本地 json_schema：把本地 _rf 改成 json_object
    old_rf = ('            _rf = {"type": "json_schema",\n'
              '                   "json_schema": {"name": "dgtf_json_repair",\n'
              '                                   "schema": {"type": "object"}}}')
    new_rf = '            _rf = {"type": "json_object"}'
    m1_src = src.replace(old_rf, new_rf, 1)
    ck("D1a 变异体源码确实被改写", m1_src != src)
    m1 = _load_engine("dgtf_v2426_m1", m1_src)
    ok1, info1 = _local_repair_ok(m1, BROKEN_LONG)
    ck("D1b 变异体：本地退回 json_object → 判红", ok1 is False, info1.get("rf"))

    old_take = '            _take = max(0, _cap - len(_user_pre))\n'
    ck("D2a 变异体源码含截断锚点", src.count(old_take) == 1)
    m2_src = src.replace(old_take, '            _take = 12000\n', 1)
    m2 = _load_engine("dgtf_v2426_m2", m2_src)
    ok2, info2 = _local_repair_ok(m2, BROKEN_LONG)
    ck("D2b 变异体：不按预算截断 → 判红", ok2 is False, info2.get("len_user"))

    old_think = ('            _eb = {"thinking": {"type": "disabled"}, "stage": "json_repair",\n'
                 '                   "chat_template_kwargs": {"enable_thinking": False}}\n')
    ck("D3a 变异体源码含关思考锚点", src.count(old_think) == 1)
    m3_src = src.replace(old_think,
                         '            _eb = {"thinking": {"type": "disabled"}, '
                         '"stage": "json_repair"}\n', 1)
    m3 = _load_engine("dgtf_v2426_m3", m3_src)
    ok3, info3 = _local_repair_ok(m3, BROKEN_LONG)
    ck("D3b 变异体：本地不关思考 → 判红", ok3 is False, info3.get("eb"))

    old_act = ('                if getattr(self, "_local_endpoint", False):\n'
               '                    try:\n'
               '                        from dgtf_v2.local_prompt_budget import record_actual as _pb_actual\n'
               '                        _pb_actual(self, _pt, _ct)\n'
               '                    except Exception:  # noqa: BLE001\n'
               '                        pass\n')
    ck("D4a 变异体源码含 record_actual 锚点", src.count(old_act) == 1)
    m4_src = src.replace(old_act, "", 1)
    m4 = _load_engine("dgtf_v2426_m4", m4_src)
    ok4, info4 = _local_repair_ok(m4, BROKEN_LONG)
    ck("D4b 变异体：去掉 json_repair 实测记录 → 判红", ok4 is False)


def main():
    group_a()
    group_b()
    group_c()
    group_d()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
