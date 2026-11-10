# -*- coding: utf-8 -*-
"""Lowest-cost LLM wrapper: deterministic cache + token estimate + stats.

Cache is content-addressed; repeated prompts never hit the API.
"""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from types import SimpleNamespace


def _key(messages, model: str, max_tokens=None) -> str:
    raw = json.dumps({"m": messages, "model": model, "max": max_tokens},
                     ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def estimate_tokens(text) -> int:
    return max(1, len(str(text or "")) // 4)


class CachingLLM:
    def __init__(self, llm, cache_dir=None, ttl_seconds=7 * 24 * 3600):
        self.llm = llm
        self.cache_path = Path(cache_dir or "runs/cache") / "llm_cache.json"
        self.ttl = int(ttl_seconds)
        self.calls = 0
        self.hits = 0
        self.estimated_input_tokens = 0
        self.estimated_saved_tokens = 0

    def _load(self):
        try:
            return json.loads(self.cache_path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _save(self, data):
        self.cache_path.parent.mkdir(parents=True, exist_ok=True)
        self.cache_path.write_text(json.dumps(data, ensure_ascii=False),
                                   encoding="utf-8")

    def chat(self, messages, **kwargs):
        model = str(getattr(self.llm, "model", "unknown"))
        key = _key(messages, model, kwargs.get("max_tokens"))
        now = time.time()
        data = self._load()
        hit = data.get(key)
        if hit and now - float(hit.get("ts") or 0) < self.ttl:
            self.hits += 1
            self.estimated_saved_tokens += int(hit.get("tokens") or 0)
            return SimpleNamespace(content=str(hit.get("content") or ""), tool_calls=[])
        resp = self.llm.chat(messages, **kwargs)
        self.calls += 1
        content = str(getattr(resp, "content", "") or "")
        tokens = sum(estimate_tokens(m.get("content") if isinstance(m, dict) else m)
                     for m in (messages or [])) + estimate_tokens(content)
        self.estimated_input_tokens += tokens
        data[key] = {"ts": now, "content": content, "tokens": tokens, "model": model}
        if len(data) > 5000:
            data = dict(sorted(data.items(), key=lambda kv: kv[1].get("ts") or 0)[-4000:])
        self._save(data)
        return resp

    def stats(self) -> dict:
        total = self.calls + self.hits
        return {"calls": self.calls, "hits": self.hits,
                "hit_rate": round(self.hits / total, 4) if total else 0.0,
                "estimated_tokens": self.estimated_input_tokens,
                "estimated_saved_tokens": self.estimated_saved_tokens,
                "cache_path": str(self.cache_path)}
