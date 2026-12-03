# -*- coding: utf-8 -*-
"""Answer cache extracted from the old route_kernel.

The cache is only an optimization for read-only Q&A: it never stores tool
side effects, and keys include provider/model/task/fingerprint so different
executors or workspaces cannot collide.
"""
from __future__ import annotations

import copy
import os
import threading
import time


class AnswerCache:
    def __init__(self, ttl_s: float = 1800.0, max_items: int = 300):
        self.ttl_s = max(0.0, float(ttl_s or 0))
        self.max_items = max(1, int(max_items or 1))
        self._items = {}
        self._lock = threading.Lock()
        self.stats = {"hit": 0, "miss": 0, "put": 0, "evict": 0}

    @staticmethod
    def key(provider: str, model: str, task: str, max_tokens: int = 0,
            fingerprint: str = "") -> str:
        norm = " ".join(str(task or "").split())
        return "%s|%s|%s|%s|%s" % (str(provider or ""), str(model or ""),
                                   int(max_tokens or 0), norm,
                                   str(fingerprint or ""))

    def get(self, key: str):
        if self.ttl_s <= 0:
            self.stats["miss"] += 1
            return None
        now = time.time()
        with self._lock:
            rec = self._items.get(str(key))
            if not rec:
                self.stats["miss"] += 1
                return None
            ts, value = rec
            if now - ts > self.ttl_s:
                self._items.pop(str(key), None)
                self.stats["miss"] += 1
                return None
            self.stats["hit"] += 1
            return copy.deepcopy(value)

    def put(self, key: str, value) -> None:
        if self.ttl_s <= 0:
            return
        with self._lock:
            if len(self._items) >= self.max_items:
                for k in list(self._items)[:max(1, self.max_items // 5)]:
                    self._items.pop(k, None)
                    self.stats["evict"] += 1
            self._items[str(key)] = (time.time(), copy.deepcopy(value))
            self.stats["put"] += 1

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
        for k in self.stats:
            self.stats[k] = 0

    def snapshot(self) -> dict:
        with self._lock:
            return {"ttl_s": self.ttl_s, "max_items": self.max_items,
                    "size": len(self._items), "stats": dict(self.stats)}


_DEFAULT = None
_DEFAULT_LOCK = threading.Lock()


def default_cache() -> AnswerCache:
    global _DEFAULT
    if _DEFAULT is not None:
        return _DEFAULT
    with _DEFAULT_LOCK:
        if _DEFAULT is None:
            if str(os.getenv("DGTF_ANSWER_CACHE", "1")).lower() in (
                    "0", "false", "off", "no"):
                ttl = 0.0
            else:
                ttl = float(os.getenv("DGTF_ANSWER_CACHE_TTL", "1800") or 1800)
            mx = int(os.getenv("DGTF_ANSWER_CACHE_MAX", "300") or 300)
            _DEFAULT = AnswerCache(ttl_s=ttl, max_items=mx)
    return _DEFAULT


def cache_source_fingerprint(root=None, ttl_s: float = 5.0) -> str:
    """Cheap workspace fingerprint reused from cost_optimizer."""
    try:
        from dgtf_engine.sa.cost_optimizer import workspace_fingerprint
        return str(workspace_fingerprint(root) or "")
    except Exception:
        return ""


def stats() -> dict:
    return default_cache().snapshot()


def clear() -> dict:
    default_cache().clear()
    return stats()
