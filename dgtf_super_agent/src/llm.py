# -*- coding: utf-8 -*-
"""OpenAI-compatible LLM client：真实 LLM 注入点，不在导入时联网。"""
from __future__ import annotations

import json
import os
import urllib.request


_LLM_CACHE_STATS = {"calls": 0, "hit": 0, "miss": 0}



_BUDGET_STATE = {"day": "", "remote": 0, "total": 0}


def _today():
    import time as _time
    return _time.strftime("%Y-%m-%d")


def budget_stats():
    return {"day": _BUDGET_STATE["day"],
            "remote_calls": _BUDGET_STATE["remote"],
            "total_calls": _BUDGET_STATE["total"],
            "remote_daily_limit": int(os.getenv("DGTF_REMOTE_DAILY_LIMIT", "0") or 0),
            "llm_daily_limit": int(os.getenv("DGTF_LLM_DAILY_LIMIT", "0") or 0)}


def _budget_reserve(remote):
    day = _today()
    if _BUDGET_STATE["day"] != day:
        _BUDGET_STATE.update({"day": day, "remote": 0, "total": 0})
    remote_limit = int(os.getenv("DGTF_REMOTE_DAILY_LIMIT", "0") or 0)
    total_limit = int(os.getenv("DGTF_LLM_DAILY_LIMIT", "0") or 0)
    if total_limit and _BUDGET_STATE["total"] >= total_limit:
        raise RuntimeError("llm_daily_budget_exceeded")
    if remote and remote_limit and _BUDGET_STATE["remote"] >= remote_limit:
        raise RuntimeError("remote_daily_budget_exceeded")
    _BUDGET_STATE["total"] += 1
    if remote:
        _BUDGET_STATE["remote"] += 1

def cache_stats() -> dict:
    """进程内统计：本次进程所有 LLM 调用的缓存命中 token 数。"""
    return dict(_LLM_CACHE_STATS)


class OpenAICompatibleClient:
    def __init__(self, base_url: str | None = None, model: str = "deepseek-chat",
                 api_key_env: str = "DEEPSEEK_API_KEY", timeout: float = 120.0):
        self.last_usage = {}
        self.total_tokens = 0
        self.cache_hit_tokens = 0
        self.cache_miss_tokens = 0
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
        _budget_reserve(not self._is_local())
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
        usage = dict(d.get("usage") or {})
        self.last_usage = usage
        self.total_tokens += int(usage.get("total_tokens") or (
            int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)))
        self.cache_hit_tokens += int(usage.get("prompt_cache_hit_tokens") or 0)
        self.cache_miss_tokens += int(usage.get("prompt_cache_miss_tokens") or 0)
        _LLM_CACHE_STATS["calls"] += 1
        _LLM_CACHE_STATS["hit"] += int(usage.get("prompt_cache_hit_tokens") or 0)
        _LLM_CACHE_STATS["miss"] += int(usage.get("prompt_cache_miss_tokens") or 0)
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
        return SimpleNamespace(content=content, tool_calls=tools, usage=usage)

    def complete(self, system: str, user: str, json_mode: bool = False) -> str:
        _budget_reserve(not self._is_local())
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
        usage = dict(d.get("usage") or {})
        self.last_usage = usage
        self.total_tokens += int(usage.get("total_tokens") or (
            int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)))
        self.cache_hit_tokens += int(usage.get("prompt_cache_hit_tokens") or 0)
        self.cache_miss_tokens += int(usage.get("prompt_cache_miss_tokens") or 0)
        _LLM_CACHE_STATS["calls"] += 1
        _LLM_CACHE_STATS["hit"] += int(usage.get("prompt_cache_hit_tokens") or 0)
        _LLM_CACHE_STATS["miss"] += int(usage.get("prompt_cache_miss_tokens") or 0)
        return str(((d.get("choices") or [{}])[0].get("message") or {}).get("content") or "")
