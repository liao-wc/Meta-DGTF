# -*- coding: utf-8 -*-
"""[V2.4.14] answer_at_stop 停止点答案的模型归因跟随实际调用判据。

- 本地 35B：_call 返回 usage.model=qwen3.6-35b-a3b，_account_native_usage
  记 native_at_stop_usage.model=qwen3.6-35b-a3b（不再硬编码 deepseek-chat）；
- 云端：deepseek-chat；usage 无 model 属性时回落 deepseek-chat（兼容测试桩）。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path
from types import SimpleNamespace

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from dgtf_v2 import answer_at_stop as a  # noqa: E402

P, F = [], []


def ck(name, cond, info=""):
    (P if cond else F).append(name)
    print(("PASS " if cond else "FAIL ") + name
          + ((" :: " + str(info)) if info and not cond else ""))


CAP = []


class _FakeCompletions:
    def create(self, **kw):
        CAP.append(kw)
        msg = SimpleNamespace(content='{"answer":"100 摄氏度"}')
        ch = SimpleNamespace(message=msg, finish_reason="stop")
        usage = SimpleNamespace(prompt_tokens=10, completion_tokens=5,
                                total_tokens=15)
        return SimpleNamespace(choices=[ch], usage=usage, model=kw.get("model"))


class _FakeChat:
    def __init__(self):
        self.completions = _FakeCompletions()


class _FakeOpenAI:
    def __init__(self, *a, **k):
        self.chat = _FakeChat()


def main():
    import openai as _oa
    orig = _oa.OpenAI
    _oa.OpenAI = _FakeOpenAI
    try:
        CAP.clear()
        _txt, usage = a._call("http://127.0.0.1:8080/v1", "k", "user")
        ck("A1 本地 _call 带实际模型进 usage",
           getattr(usage, "model", "") == "qwen3.6-35b-a3b"
           and CAP[-1].get("model") == "qwen3.6-35b-a3b", usage)
        r = {"llm_calls": 0, "llm_tokens": 0, "api_usage": {},
             "budget": {"used_tokens": 0}}
        a._account_native_usage(r, usage)
        rec = r.get("native_at_stop_usage") or {}
        ck("A2 记账 model=qwen3.6-35b-a3b（不再 deepseek-chat）",
           rec.get("model") == "qwen3.6-35b-a3b"
           and r["llm_calls"] == 1 and r["llm_tokens"] == 15
           and r["budget"]["used_tokens"] == 15, rec)

        CAP.clear()
        _txt2, usage2 = a._call("https://api.deepseek.com/v1", "k", "user")
        ck("A3 云端仍 deepseek-chat",
           getattr(usage2, "model", "") == "deepseek-chat", usage2)

        r2 = {}
        a._account_native_usage(r2, SimpleNamespace(
            prompt_tokens=1, completion_tokens=1, total_tokens=2))
        ck("A4 无 model 属性的 usage 回落 deepseek-chat",
           (r2.get("native_at_stop_usage") or {}).get("model")
           == "deepseek-chat", r2.get("native_at_stop_usage"))
    finally:
        _oa.OpenAI = orig

    src = (HERE / "answer_at_stop.py").read_text(encoding="utf-8")
    led = (HERE / "usage_ledger.py").read_text(encoding="utf-8")
    ck("B1 记账实现不硬编码 model=deepseek-chat（模型取自 usage.model）",
       '"model": "deepseek-chat"' not in led
       and 'str(_field(usage, "model") or "deepseek-chat")' in led
       and "usage_ledger" in src)

    print("PASS %d / FAIL %d" % (len(P), len(F)))
    return 0 if not F else 1


if __name__ == "__main__":
    sys.exit(main())
