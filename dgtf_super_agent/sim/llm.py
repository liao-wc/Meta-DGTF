"""脚本化 LLM：按预设剧本返回，不联网、不计费、可重放。

剧本是一条行为序列，每个元素：
    {"kind": "ok",        "content": "...", "tokens": 128}
    {"kind": "malformed", "content": "{\\"answer\\": 1"}      # 直觉上的坏 JSON
    {"kind": "empty",     "content": ""}
    {"kind": "raise",     "error": "HTTP 429 (simulated)"}
剧本用完后的行为由 `on_empty` 决定：repeat_last（默认）/ raise。
"""
from __future__ import annotations

from types import SimpleNamespace


class ScriptedLLM:
    """与 llm.OpenAICompatibleClient 的 duck-type 替身。"""

    def __init__(self, script=None, on_empty="repeat_last", default_text="模拟回答"):
        self.script = list(script or [])
        self.on_empty = on_empty
        self.default_text = default_text
        self.calls = []
        self.last_usage = {}
        self.total_tokens = 0

    def _next(self):
        # 语义：按顺序消费剧本，消费到只剩最后一条后一直重复它（on_empty=repeat_last）。
        if not self.script:
            return {"kind": "ok", "content": self.default_text}
        if len(self.script) == 1:
            return self.script[0]
        return self.script.pop(0)

    def _call(self, messages, **kw):
        behavior = self._next()
        kind = str(behavior.get("kind") or "ok")
        self.calls.append({"kind": kind, "n_messages": len(messages or [])})
        if kind == "raise":
            raise RuntimeError(behavior.get("error") or "simulated llm error")
        if kind == "empty":
            return SimpleNamespace(content="", tool_calls=None, usage={})
        if kind == "malformed":
            return SimpleNamespace(content=behavior.get("content") or "{", tool_calls=None, usage={})
        text = str(behavior.get("content") or self.default_text)
        toks = int(behavior.get("tokens") or 128)
        self.last_usage = {"prompt_tokens": 64, "completion_tokens": toks}
        self.total_tokens += toks
        return SimpleNamespace(content=text, tool_calls=None,
                               usage=dict(self.last_usage))

    def chat(self, messages, temperature=0.2, max_tokens=None, **kw):
        return self._call(messages, temperature=temperature, max_tokens=max_tokens)

    def complete(self, system, user, json_mode=False):
        return self._call([{"role": "system", "content": system},
                           {"role": "user", "content": user}]).content

    def body(self, system, user, json_mode=False):
        return {"model": "sim", "messages": [{"role": "system", "content": system}]}


class LLMFactory:
    """可被绑定到 `llm.OpenAICompatibleClient` 的工厂：每次实例化拿到同一份剧本。"""

    def __init__(self, script=None, on_empty="repeat_last", default_text="模拟回答"):
        self.script = list(script or [])
        self.on_empty = on_empty
        self.default_text = default_text
        self.instances = []

    def __call__(self, *args, **kwargs):
        client = ScriptedLLM(list(self.script), self.on_empty, self.default_text)
        self.instances.append(client)
        return client

    @property
    def calls(self):
        return [c for inst in self.instances for c in inst.calls]

    @property
    def tokens(self):
        return sum(int(inst.total_tokens) for inst in self.instances)
