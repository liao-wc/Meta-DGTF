# -*- coding: utf-8 -*-
"""[V2.4.10] 本地端点主链显式传 chat_template_kwargs.enable_thinking 判据。

本地 qwen3.6-35b 默认开思考（llama-server 不认 DeepSeek 式 thinking 参数）：
引擎 thinking=off 时本地仍在思考（实测同请求 11.8s vs 1.7s）。
本版在 LLM 层对本地端点统一传 chat_template_kwargs.enable_thinking，
与引擎 thinking 档一致；云端端点不得带该字段（避免不兼容参数）。
"""
from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
ENG_DIR = HERE / "engine"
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
_spec = importlib.util.spec_from_file_location("dgtf_v2410_local_thinking", ENGINE)
ENG = importlib.util.module_from_spec(_spec)
sys.modules["dgtf_v2410_local_thinking"] = ENG
_spec.loader.exec_module(ENG)

REC = []


def _mk_resp():
    msg = SimpleNamespace(content='{"ok": true}')
    ch = SimpleNamespace(message=msg, finish_reason="stop")
    usage = SimpleNamespace(total_tokens=5, prompt_tokens=3,
                            completion_tokens=2)
    return SimpleNamespace(choices=[ch], usage=usage,
                           model="qwen3.6-35b-a3b")


class _FakeCompletions:
    def create(self, **kw):
        REC.append(kw)
        return _mk_resp()


class _FakeChat:
    def __init__(self):
        self.completions = _FakeCompletions()


class _FakeOpenAI:
    def __init__(self, *a, **k):
        self.chat = _FakeChat()


def _mk_llm(base, th="disabled"):
    cfg = {"api": {"base_url": base, "key": "local-shim",
                   "default_model": "qwen3.6-35b-a3b",
                   "reasoner_model": "qwen3.6-35b-a3b", "timeout": 30,
                   "thinking": {"default": th, "stages": {}}},
           "output": {}}
    return ENG.LLM(cfg)


def main():
    orig = ENG.openai.OpenAI
    ENG.openai.OpenAI = _FakeOpenAI
    try:
        REC.clear()
        llm = _mk_llm("http://127.0.0.1:8080/v1", "disabled")
        llm.call("sys", "usr", json_mode=True, stage="x", cost_stage="x")
        eb = REC[-1].get("extra_body") or {}
        ck("A1 本地 + thinking off ⇒ enable_thinking=False",
           isinstance(eb.get("chat_template_kwargs"), dict)
           and eb["chat_template_kwargs"].get("enable_thinking") is False
           and (REC[-1].get("response_format") or {}).get("type") == "json_schema",
           eb)

        REC.clear()
        llm2 = _mk_llm("http://127.0.0.1:8080/v1", "enabled")
        llm2.call("sys", "usr", stage="x", cost_stage="x")
        eb2 = REC[-1].get("extra_body") or {}
        ck("A2 本地 + thinking on ⇒ enable_thinking=True",
           (eb2.get("chat_template_kwargs") or {}).get("enable_thinking") is True,
           eb2)

        REC.clear()
        llm3 = _mk_llm("https://api.deepseek.com/v1", "disabled")
        llm3.call("sys", "usr", json_mode=True, stage="x", cost_stage="x")
        eb3 = REC[-1].get("extra_body") or {}
        ck("A3 云端端点不带 chat_template_kwargs",
           "chat_template_kwargs" not in eb3, eb3)

        ck("A4 LLM.__init__ 置 _local_endpoint 标记",
           getattr(_mk_llm("http://127.0.0.1:8080/v1"), "_local_endpoint", None) is True
           and getattr(_mk_llm("https://api.deepseek.com/v1"),
                       "_local_endpoint", None) is False)
    finally:
        ENG.openai.OpenAI = orig

    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
