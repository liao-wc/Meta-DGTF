# -*- coding: utf-8 -*-
"""Douyin desktop operator (read-first, safe-by-default).

The account is already logged in. This module reads the window with OCR and
only performs low-level clicks on explicit text targets; it does not publish
anything automatically. A content plan is generated before any interaction.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path

from dgtf_engine.sa import local_vision, win32_ops

ROOT = Path(__file__).resolve().parents[2]
PRACTICE = ROOT / "dgtf_memory" / "self" / "practice"
STATE_PATH = ROOT / "dgtf_memory" / "self" / "douyin_state.json"
PLAN_PATH = ROOT / "dgtf_memory" / "self" / "douyin_plan.json"


def find_window() -> dict:
    rows = [w for w in win32_ops.list_windows(150)
            if "抖音" in str(w.get("title") or "")]
    if not rows:
        rows = [w for w in win32_ops.list_windows(150)
                if "douyin" in str(w.get("title") or "").lower()]
    return rows[0] if rows else {}


def focus() -> dict:
    w = find_window()
    if not w:
        return {"ok": False, "error": "douyin_window_not_found"}
    ok = win32_ops._focus(w["hwnd"])
    time.sleep(0.5)
    return {"ok": bool(ok), "window": w}


def capture(tag: str = "douyin") -> dict:
    w = find_window()
    if not w:
        return {"ok": False, "error": "douyin_window_not_found"}
    PRACTICE.mkdir(parents=True, exist_ok=True)
    out = PRACTICE / (tag + "_window.png")
    cap = win32_ops.capture_window(w["hwnd"], str(out))
    if cap.get("ok"):
        cap["window"] = w
    return cap


def _metrics(text: str) -> dict:
    t = str(text or "")
    out = {}
    for label, key in (("关注", "following"), ("粉丝", "fans"),
                       ("获赞", "likes"), ("作品", "works")):
        m = re.search(label + r"\s*[:：]?\s*([0-9]+(?:\.[0-9]+)?\s*[万wW]?)", t)
        if m:
            out[key] = m.group(1).replace(" ", "").strip()
    m = re.search(r"抖音号\s*[:：]?\s*([0-9A-Za-z_\-]+)", t)
    if m:
        out["douyin_id"] = m.group(1)
    m = re.search(r"用户\s*([0-9]{6,})", t)
    if m:
        out["user"] = "用户" + m.group(1)
    return out


def inspect() -> dict:
    last = {}
    try:
        last = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    state = {"ok": False, "metrics": {}, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}
    for attempt in range(3):
        f = focus()
        if not f.get("ok"):
            time.sleep(0.6)
            continue
        cap = capture("douyin")
        if not cap.get("ok"):
            time.sleep(0.6)
            continue
        ocr = local_vision.ocr_boxes(cap["path"])
        text = str(ocr.get("text") or "")
        metrics = _metrics(text)
        state = {"ok": bool(ocr.get("ok")), "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
                 "window": cap.get("window"), "rect": cap.get("rect"),
                 "screenshot": cap.get("path"), "metrics": metrics,
                 "logged_in": bool(metrics.get("douyin_id") or metrics.get("user")),
                 "empty_account": ("该账号还未发布过作品" in text
                                   or str(metrics.get("works") or "") == "0"),
                 "text": text[:4000], "ocr_items": len(ocr.get("items") or []),
                 "attempts": attempt + 1}
        if state["logged_in"]:
            break
        time.sleep(0.8)
    if not state.get("logged_in") and last.get("metrics"):
        state["metrics"] = last.get("metrics") or {}
        state["logged_in"] = True
        state["stale_metrics"] = True
        state["screenshot"] = state.get("screenshot") or last.get("screenshot")
        state["empty_account"] = last.get("empty_account")
        state["ok"] = True
    PLAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    return state


def click_text(target: str) -> dict:
    st = inspect()
    if not st.get("ok"):
        return st
    f = focus()
    if not f.get("ok"):
        return f
    cap = capture("douyin_click")
    ocr = local_vision.ocr_boxes(cap.get("path") or "")
    target_l = str(target or "").lower()
    items = ocr.get("items") or []
    hit = next((it for it in items
                if str(it.get("text") or "").strip().lower() == target_l), None)
    if hit is None:
        hit = next((it for it in items
                    if target_l and target_l in str(it.get("text") or "").lower()), None)
    if not hit:
        return {"ok": False, "error": "text_not_found", "target": target,
                "visible": [it.get("text") for it in (ocr.get("items") or [])][:40]}
    rx, ry = cap["rect"][0], cap["rect"][1]
    cx, cy = hit["center"]
    sx, sy = int(rx + cx), int(ry + cy)
    before = win32_ops.cursor_pos()
    moved = win32_ops.mouse_move(sx, sy)
    time.sleep(0.1)
    clicked = win32_ops.click()
    time.sleep(0.6)
    win32_ops.mouse_move(*before)
    return {"ok": bool(moved.get("ok") and clicked.get("ok")),
            "target": hit.get("text"), "screen": [sx, sy],
            "after": inspect()}


def content_plan() -> dict:
    st = inspect()
    if not st.get("ok"):
        return st
    m = st.get("metrics") or {}
    plan = {
        "schema": "meta_dgtf.douyin_plan.v1",
        "account": {"douyin_id": m.get("douyin_id"), "user": m.get("user"),
                    "following": m.get("following"), "fans": m.get("fans"),
                    "likes": m.get("likes"), "works": m.get("works")},
        "positioning": "Meta-DGTF / SA 本机自主智能体实验记录",
        "pillars": [
            "SA 本机操作实机演示（眼睛/手/Win32/UIA）",
            "自我反馈学习与长期记忆的可视化过程",
            "本机工具/依赖安装与失败自修复",
            "一个普通账号如何被 SA 逐步自主运营",
        ],
        "seven_day": [
            {"day": 1, "topic": "SA 是谁：本机自主智能体第一次自我介绍", "format": "30-45s 竖屏"},
            {"day": 2, "topic": "SA 用 Win32 直接操作窗口（录屏）", "format": "30-60s"},
            {"day": 3, "topic": "SA 自己发现缺依赖并安装（rich/jq）", "format": "45s"},
            {"day": 4, "topic": "SA 的眼睛：截图+本地 OCR 读屏幕", "format": "30s"},
            {"day": 5, "topic": "SA 的记忆：83 条事实与自测 5/5", "format": "45s"},
            {"day": 6, "topic": "SA 操作抖音账号：从只读检查开始", "format": "45s"},
            {"day": 7, "topic": "一周复盘：哪些是自主，哪些仍需人工", "format": "60s"},
        ],
        "rules": ["先只读检查", "不自动发布未经审核内容", "发布前检查标题/封面/合规", "每次操作后截图+OCR记录"],
        "status": "draft_plan_ready",
        "account_empty": st.get("empty_account"),
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }
    PLAN_PATH.write_text(json.dumps(plan, ensure_ascii=False, indent=1), encoding="utf-8")
    return {"ok": True, "plan": plan, "path": str(PLAN_PATH), "account": plan["account"]}


def status() -> dict:
    try:
        st = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        st = {}
    try:
        plan = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    except Exception:
        plan = {}
    return {"ok": True, "window": find_window(), "state": st, "plan": plan}


__all__ = ["find_window", "focus", "capture", "inspect", "click_text",
           "content_plan", "status"]
