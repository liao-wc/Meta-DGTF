# -*- coding: utf-8 -*-
"""OpenAI-compatible LLM client：真实 LLM 注入点，不在导入时联网。"""
from __future__ import annotations

import json
import os
import urllib.request


class OpenAICompatibleClient:
    def __init__(self, base_url: str | None = None, model: str = "deepseek-chat",
                 api_key_env: str = "DEEPSEEK_API_KEY", timeout: float = 120.0):
        self.base_url = (base_url or os.getenv("DGTF_LLM_BASE_URL")
                         or "https://api.deepseek.com/v1").rstrip("/")
        self.model = model
        self.api_key_env = api_key_env
        self.timeout = float(timeout)

    @property
    def url(self) -> str:
        return self.base_url + "/chat/completions"

    def body(self, system: str, user: str, json_mode: bool = False) -> dict:
        b = {"model": self.model,
             "messages": [{"role": "system", "content": system},
                          {"role": "user", "content": user}],
             "temperature": 0.2}
        if json_mode:
            b["response_format"] = {"type": "json_object"}
        return b

    def _key(self):
        return os.getenv(self.api_key_env, "").strip()

    def _is_local(self):
        return "127.0.0.1" in self.base_url or "localhost" in self.base_url

    def chat(self, messages, temperature: float = 0.2, max_tokens: int | None = None,
             **kwargs) -> object:
        """OpenAI-compatible chat, including tool_calls parsing."""
        from types import SimpleNamespace
        key = self._key()
        if not key and not self._is_local():
            raise RuntimeError("LLM API key missing: " + self.api_key_env)
        body = {"model": self.model, "messages": list(messages or []),
                "temperature": float(temperature)}
        if max_tokens:
            body["max_tokens"] = int(max_tokens)
        if kwargs.get("tools"):
            body["tools"] = kwargs["tools"]
            body["tool_choice"] = kwargs.get("tool_choice") or "auto"
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        req = urllib.request.Request(self.url, data=data, headers=headers,
                                     method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            d = json.loads(resp.read().decode("utf-8", "replace"))
        message = ((d.get("choices") or [{}])[0].get("message") or {})
        content = str(message.get("content") or "")
        tools = []
        for item in (message.get("tool_calls") or []):
            fn = item.get("function") or {}
            tools.append(SimpleNamespace(
                id=str(item.get("id") or ""), type=str(item.get("type") or "function"),
                function=SimpleNamespace(
                    name=str(fn.get("name") or ""),
                    arguments=fn.get("arguments") or "{}")))
        return SimpleNamespace(content=content, tool_calls=tools)

    def complete(self, system: str, user: str, json_mode: bool = False) -> str:
        key = os.getenv(self.api_key_env, "").strip()
        if not key:
            raise RuntimeError("LLM API key missing: " + self.api_key_env)
        data = json.dumps(self.body(system, user, json_mode), ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            self.url, data=data,
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + key},
            method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            d = json.loads(resp.read().decode("utf-8", "replace"))
        return str(((d.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
