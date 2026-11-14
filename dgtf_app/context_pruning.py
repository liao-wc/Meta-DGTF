# -*- coding: utf-8 -*-
"""CADF-style context pruning pilot (config-gated, disabled by default)."""
from __future__ import annotations

import json
import re
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CONFIG = ROOT / "dgtf_memory" / "cadf_config.json"
_TERM_RE = re.compile(r"[A-Za-z0-9_]{2,}|[\u4e00-\u9fff]{1,4}")
_CACHE = {"t": 0.0, "cfg": None}
_LOCK = threading.Lock()


def config() -> dict:
    with _LOCK:
        if _CACHE["cfg"] is not None and time.time() - _CACHE["t"] < 10:
            return dict(_CACHE["cfg"])
    cfg = {"enabled": False, "max_chars": 4000}
    try:
        if CONFIG.is_file():
            cfg.update(json.loads(CONFIG.read_text(encoding="utf-8")) or {})
    except Exception:
        pass
    with _LOCK:
        _CACHE["cfg"] = cfg
        _CACHE["t"] = time.time()
    return dict(cfg)


def enabled() -> bool:
    return bool(config().get("enabled"))


def _terms(text: str) -> set:
    return {t.lower() for t in _TERM_RE.findall(str(text or ""))}


def prune_context(text: str, query: str, max_chars: int = 4000) -> str:
    """Select query-relevant lines, preserving order; fall back to truncation."""
    text = str(text or "")
    try:
        max_chars = max(200, min(20000, int(max_chars or 4000)))
    except Exception:
        max_chars = 4000
    if len(text) <= max_chars:
        return text
    want = _terms(query)
    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        return text[:max_chars]
    scored = []
    for i, ln in enumerate(lines):
        have = _terms(ln)
        score = len(want & have) if want else 0
        # keep structural/evidence-like lines with a small prior
        if any(k in ln for k in ("事实", "结论", "依据", "Fact:", "Result:")):
            score += 0.25
        scored.append((score, i, ln))
    scored.sort(key=lambda x: (-x[0], x[1]))
    picked = []
    total = 0
    for score, idx, ln in scored:
        if total + len(ln) + 1 > max_chars:
            continue
        picked.append((idx, ln))
        total += len(ln) + 1
        if total >= max_chars * 0.9:
            break
    if not picked:
        return text[:max_chars]
    picked.sort(key=lambda x: x[0])
    out = "\n".join(ln for _, ln in picked)
    if not out.strip():
        return text[:max_chars]
    return out[:max_chars]
