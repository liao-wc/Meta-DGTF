# -*- coding: utf-8 -*-
"""答案卫生扫描：模板泄漏与危险成功标记（检测，不自动改语义）。"""
from __future__ import annotations

import json
from pathlib import Path

MARKERS = ("===WEB-NEED===", "显化说明", "模板", "SQL", "python")
DANGER = ("clean=True", "4/4 达标", "过程门 ✅", "所有行动")


def scan(text: str) -> dict:
    t = str(text or "")
    found = [m for m in MARKERS if m in t]
    danger = [d for d in DANGER if d in t]
    return {"markers": found, "danger_claims": danger,
            "clean": not found and not danger,
            "chars": len(t)}


def report(packed: dict) -> dict:
    parts = [str(packed.get("answer") or "")]
    for v in (packed.get("views") or {}).values():
        try:
            parts.append(json.dumps(v, ensure_ascii=False, default=str))
        except Exception:  # noqa: BLE001
            parts.append(str(v))
    res = scan("\n".join(parts))
    res["schema"] = "dgtf.answer_hygiene.v0"
    res["note"] = "只检测，不自动改答案语义"
    return res
