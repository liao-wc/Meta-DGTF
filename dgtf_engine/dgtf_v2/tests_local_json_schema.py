# -*- coding: utf-8 -*-
"""[V2.4.11] 本地端点 json_mode 用 json_schema 硬约束 + 剩余 LLM 调用本地化。

- 引擎 LLM.call：本地端点 json_mode → response_format type=json_schema；
  云端仍 json_object。
- _local_llm_openai_body：本地档 json_mode → json_schema。
- answer_at_stop / choice_solver：本地端点优先（model/端点跟本地 35B）。
"""
from __future__ import annotations

import importlib.util
import json
import re
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ENG_DIR = HERE / "engine"
sys.path.insert(0, str(HERE.parent))
P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


def _highest():
    cands = list(ENG_DIR.glob("Meta-DGTF-V*.py"))

    def ver(p):
        m = re.search(r"V(\d+)\.(\d+)\.(\d+)", p.name)
        return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)

    cands.sort(key=ver)
    return cands[-1]


ENGINE = _highest()
_spec = importlib.util.spec_from_file_location("dgtf_v2411_json_schema", ENGINE)
ENG = importlib.util.module_from_spec(_spec)
sys.modules["dgtf_v2411_json_schema"] = ENG
_spec.loader.exec_module(ENG)

REC = []


def _mk_resp(content='{"ok": true}'):
    msg = SimpleNamespace(content=content)
    ch = SimpleNamespace(message=msg, finish_reason="stop")
    usage = SimpleNamespace(total_tokens=5, prompt_tokens=3,
                            completion_tokens=2)
    return SimpleNamespace(choices=[ch], usage=usage, model="qwen3.6-35b-a3b")


class _FakeCompletions:
    def create(self, **kw):
        REC.append(kw)
        return _mk_resp()


class _FakeChat:
    def __init__(self):
        self.completions = _FakeCompletions()


class _FakeOpenAI:
    def __init__(self, *a, **k):
        self.init = k
        self.chat = _FakeChat()


def _mk_llm(base, th="disabled"):
    cfg = {"api": {"base_url": base, "key": "local-shim",
                   "default_model": "qwen3.6-35b-a3b",
                   "reasoner_model": "qwen3.6-35b-a3b", "timeout": 30,
                   "thinking": {"default": th, "stages": {}}},
           "output": {}}
    return ENG.LLM(cfg)


def group_engine():
    orig = ENG.openai.OpenAI
    ENG.openai.OpenAI = _FakeOpenAI
    try:
        REC.clear()
        _mk_llm("http://127.0.0.1:8080/v1").call(
            "sys", "usr", json_mode=True, stage="x", cost_stage="x")
        rf = REC[-1].get("response_format")
        ck("A1 本地 json_mode → json_schema",
           isinstance(rf, dict) and rf.get("type") == "json_schema"
           and (rf.get("json_schema") or {}).get("schema") == {"type": "object"},
           rf)

        REC.clear()
        _mk_llm("https://api.deepseek.com/v1").call(
            "sys", "usr", json_mode=True, stage="x", cost_stage="x")
        ck("A2 云端 json_mode 仍 json_object",
           REC[-1].get("response_format") == {"type": "json_object"},
           REC[-1].get("response_format"))

        b = ENG._local_llm_openai_body(
            {"messages": [{"role": "user", "content": "x"}], "json_mode": True},
            "")
        ck("A3 _local_llm_openai_body json_schema",
           (b.get("response_format") or {}).get("type") == "json_schema", b)
        b2 = ENG._local_llm_openai_body(
            {"messages": [{"role": "user", "content": "x"}], "json_mode": False},
            "")
        ck("A4 非 json_mode 不带 response_format",
           "response_format" not in b2, b2)
    finally:
        ENG.openai.OpenAI = orig


def group_modules():
    import openai as _oa
    from dgtf_v2 import answer_at_stop as aas
    from dgtf_v2 import choice_solver as cs

    orig = _oa.OpenAI
    _oa.OpenAI = _FakeOpenAI
    try:
        REC.clear()
        txt = "{\"answer\":\"A\",\"reason\":\"r\",\"eliminated\":{}}"
        c = aas._call("http://127.0.0.1:8080/v1", "k", "user")
        ck("B1 answer_at_stop 本地：model=35B + json_schema + 关思考",
           REC[-1].get("model") == "qwen3.6-35b-a3b"
           and (REC[-1].get("response_format") or {}).get("type") == "json_schema"
           and (REC[-1].get("extra_body") or {}).get(
               "chat_template_kwargs", {}).get("enable_thinking") is False, REC[-1])

        REC.clear()
        aas._call("https://api.deepseek.com/v1", "k", "user")
        ck("B2 answer_at_stop 云端：deepseek-chat 且无 json_schema",
           REC[-1].get("model") == "deepseek-chat"
           and "response_format" not in REC[-1], REC[-1].get("model"))

        REC.clear()
        _oa.OpenAI = _FakeOpenAI
        _orig_create = _FakeCompletions.create

        def _create_capture(self, **kw):
            REC.append(kw)
            return _mk_resp(txt)

        _FakeCompletions.create = _create_capture
        try:
            r = cs.solve("题\nA. 甲\nB. 乙\nC. 丙\nD. 丁\n请只输出最终选项字母。")
        finally:
            _FakeCompletions.create = _orig_create
        ck("B3 choice_solver 走本地 35B + json_schema",
           r.get("ok") and r.get("answer") == "A"
           and REC and REC[-1].get("model") == "qwen3.6-35b-a3b"
           and (REC[-1].get("response_format") or {}).get("type") == "json_schema",
           (r, REC[-1] if REC else None))
    finally:
        _oa.OpenAI = orig

    ck("B4 standalone_synthesis 配置 base_url 优先于 env",
       "str(api.get(\"base_url\") or \"\").strip()" in
       (HERE / "standalone_synthesis.py").read_text(encoding="utf-8"))


def main():
    group_engine()
    group_modules()
    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
