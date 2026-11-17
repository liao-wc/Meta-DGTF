# -*- coding: utf-8 -*-
"""External evidence retrieval for native layers (optional, explicit)."""
from __future__ import annotations

import time


def retrieve(question: str, max_results: int = 3, timeout: float = 12.0) -> dict:
    t0 = time.time()
    try:
        from ..web_search import search
        rows, status = search(str(question or ""),
                              max_results=max(1, min(8, int(max_results))),
                              timeout=float(timeout))
    except Exception as exc:  # noqa: BLE001
        return {"schema": "meta_dgtf.native.evidence.v1",
                "status": "error", "rows": [],
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:200]),
                "elapsed_s": round(time.time() - t0, 3)}
    clean = []
    for r in (rows or []):
        if not isinstance(r, dict):
            continue
        clean.append({"title": str(r.get("title") or "")[:200],
                      "url": str(r.get("url") or "")[:400],
                      "claim": str(r.get("claim") or "")[:1200],
                      "date": str(r.get("date") or "")[:40]})
    return {"schema": "meta_dgtf.native.evidence.v1",
            "status": str(status or ("ok" if clean else "no_result")),
            "rows": clean[:8], "error": "",
            "elapsed_s": round(time.time() - t0, 3)}
