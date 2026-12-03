# -*- coding: utf-8 -*-
"""DSH spill-policy 的 SA 适配：大工具输出落盘，只把预览喂回模型。

原则：
- 只在工具结果超阈值时触发；
- 落盘位置限定在工作区 dgtf_memory/spill；
- 返回预览 + 稳定路径，模型可用 read_file 再读；
- 路径与大小写回 tool_result，便于审计。
"""
from __future__ import annotations

import hashlib
import os
import time
from pathlib import Path

DEFAULT_SPILL_THRESHOLD = 8000
DEFAULT_PREVIEW_CHARS = 4000
SPILL_DIR = Path("dgtf_memory") / "spill"


def _preview(text: str, n: int) -> str:
    s = str(text or "")
    if len(s) <= n:
        return s
    return s[:n] + "\n…[spill preview truncated; full output in spill file]…"


def maybe_spill(root, text, threshold=None, preview_chars=None) -> dict:
    s = str(text or "")
    try:
        threshold = int(threshold or os.getenv("DGTF_SA_SPILL_CHARS")
                        or DEFAULT_SPILL_THRESHOLD)
        preview_chars = int(preview_chars or DEFAULT_PREVIEW_CHARS)
    except (TypeError, ValueError):
        threshold, preview_chars = DEFAULT_SPILL_THRESHOLD, DEFAULT_PREVIEW_CHARS
    if len(s) <= max(1000, threshold):
        return {"text": s, "path": "", "bytes": 0, "spilled": False}
    digest = hashlib.sha256(s.encode("utf-8", "replace")).hexdigest()[:12]
    name = "spill-%d-%s.txt" % (int(time.time() * 1000), digest)
    rel = str(SPILL_DIR / name).replace("\\", "/")
    try:
        base = Path(root or ".").resolve()
        target = (base / SPILL_DIR / name).resolve()
        if not str(target).startswith(str(base)):
            return {"text": _preview(s, preview_chars), "path": "", "bytes": 0,
                    "spilled": False}
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(s, encoding="utf-8")
    except Exception:
        return {"text": _preview(s, preview_chars), "path": "", "bytes": 0,
                "spilled": False}
    return {"text": _preview(s, preview_chars), "path": rel,
            "bytes": len(s.encode("utf-8", "replace")), "spilled": True}
