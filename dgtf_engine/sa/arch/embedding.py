# -*- coding: utf-8 -*-
"""可选本地 BGE embedding 客户端（127.0.0.1:8771）。

无服务/超时自动回退，调用方不得因 embedding 失败而失败。
"""
from __future__ import annotations

import hashlib
import json
import threading
import time
import urllib.request

_URL = "http://127.0.0.1:8771"
_TIMEOUT = 1.5
_LOCK = threading.Lock()
_CACHE: dict[str, list] = {}
_CACHE_MAX = 512
_STATUS = {"ok": None, "ts": 0.0}
_EMBED_FN = None   # 测试可注入


def _key(text: str) -> str:
    return hashlib.sha1(str(text or "").encode("utf-8")).hexdigest()


def health(timeout: float = 0.6) -> bool:
    now = time.time()
    if _STATUS["ok"] is not None and now - _STATUS["ts"] < 30:
        return bool(_STATUS["ok"])
    try:
        with urllib.request.urlopen(_URL + "/health", timeout=timeout) as r:
            ok = bool(json.loads(r.read().decode("utf-8")).get("ok"))
    except Exception:
        ok = False
    _STATUS.update({"ok": ok, "ts": now})
    return ok


def embed_texts(texts: list) -> list | None:
    """返回向量列表；失败返回 None。"""
    texts = [str(x or "") for x in (texts or [])]
    if not texts:
        return []
    if _EMBED_FN is not None:
        try:
            out = _EMBED_FN(texts)
            return list(out) if out is not None else None
        except Exception:
            return None
    if not health():
        return None
    try:
        body = json.dumps({"texts": texts}, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(_URL + "/embed", data=body,
                                     headers={"Content-Type": "application/json"},
                                     method="POST")
        with urllib.request.urlopen(req, timeout=_TIMEOUT) as r:
            d = json.loads(r.read().decode("utf-8"))
        vecs = d.get("vectors")
        if not isinstance(vecs, list) or len(vecs) != len(texts):
            return None
        return vecs
    except Exception:
        return None


def embed_cached(texts: list) -> list | None:
    texts = [str(x or "") for x in (texts or [])]
    if not texts:
        return []
    keys = [_key(x) for x in texts]
    missing = [(k, t) for k, t in zip(keys, texts) if k not in _CACHE]
    if missing:
        vecs = embed_texts([t for _k, t in missing])
        if vecs is None:
            return None
        with _LOCK:
            for (k, _t), v in zip(missing, vecs):
                _CACHE[k] = v
            while len(_CACHE) > _CACHE_MAX:
                _CACHE.pop(next(iter(_CACHE)))
    with _LOCK:
        return [_CACHE[k] for k in keys]


def stats() -> dict:
    with _LOCK:
        n = len(_CACHE)
    return {"enabled": bool(health()), "cached": n, "dim": 512,
            "url": _URL}
