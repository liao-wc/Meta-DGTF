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


def guard(packed: dict, answer_text: str = "") -> dict:
    """卫生门：模板泄漏/危险标记存在时强制 answer_ready=False。"""
    try:
        views_txt = json.dumps(packed.get("views") or {}, ensure_ascii=False,
                               default=str)
    except Exception:  # noqa: BLE001
        views_txt = str(packed.get("views") or {})
    rep = scan(str(answer_text or "") + "\n" + views_txt)
    rep["schema"] = "dgtf.answer_hygiene.v0"
    rep["note"] = "只检测，不自动改答案语义"
    packed["answer_hygiene"] = rep
    dt = packed.get("decision_trace") or {}
    if (not rep.get("clean")) and dt.get("answer_ready"):
        dt["raw_answer_ready"] = bool(dt.get("raw_answer_ready") or True)
        dt["answer_ready"] = False
        dt["answer_ready_reason"] = (
            "答案卫生未过：模板泄漏/危险成功标记 "
            + ",".join((rep.get("markers") or [])
                       + (rep.get("danger_claims") or []))[:120])
    return rep


def strip_template_leaks(text: str) -> str:
    """去掉最终 md 里的 WEB-NEED 协议标记（不改其它语义）。"""
    out = []
    for line in str(text or "").splitlines():
        if line.strip().startswith("===WEB-NEED==="):
            continue
        out.append(line.replace("===WEB-NEED===", ""))
    return "\n".join(out)
