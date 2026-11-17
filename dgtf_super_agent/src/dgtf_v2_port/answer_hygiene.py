# -*- coding: utf-8 -*-
"""答案卫生扫描：模板泄漏与危险成功标记（检测，不自动改语义）。"""
from __future__ import annotations

import json
import re
from pathlib import Path

MARKERS = ("===WEB-NEED===",)
DANGER = ("clean=True", "4/4 达标", "过程门 ✅")
SELF_DEFEAT_PATTERNS = [
    r"伪合",
    r"换题",
    r"答非所问",
    r"没有正面回答",
    r"原问题.{0,12}(仍|没有).{0,8}(悬|答|回答)",
    # 自陈「换对象」并明说不是逼近答案：方法替换，不能 ready。
    r"换对象.{0,24}并非.{0,12}逼近",
]
CONTRADICTION_PATTERNS = [
    (r"clean[=:：\s]*True", r"closure_gap|有缺口|缺口\s*[1-9]|遗留\s*[1-9]"),
    (r"达标层\s*4/4", r"有缺口|缺口\s*[1-9]|gaps?\s*[1-9]"),
]


def scan(text: str) -> dict:
    t = str(text or "")
    found = [m for m in MARKERS if m in t]
    danger = [d for d in DANGER if d in t]
    contra = [{"claim": a, "conflict": b}
              for a, b in CONTRADICTION_PATTERNS
              if re.search(a, t) and re.search(b, t)]
    self_defeat = [pat for pat in SELF_DEFEAT_PATTERNS if re.search(pat, t)]
    return {"markers": found, "danger_claims": danger,
            "contradictions": contra,
            "self_defeat": self_defeat,
            "clean": (not found) and (not danger) and (not contra),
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
    if rep.get("self_defeat") and dt.get("answer_ready"):
        dt["raw_answer_ready"] = bool(dt.get("raw_answer_ready") or True)
        dt["answer_ready"] = False
        dt["answer_ready_reason"] = (
            "答案自陈换题/伪合，禁止 ready：" + ",".join(rep["self_defeat"])[:120])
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
