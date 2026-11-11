# -*- coding: utf-8 -*-
"""App 对话控制面的服务端统一状态机。

只维护“主/子会话登记 + 当前会话 + 待进入状态 + 优先级”，
DSH session 的创建/pin 由 server 层回调完成。
"""
from __future__ import annotations

import json
import time
from pathlib import Path

VERSION = 1


def default_path():
    return Path(__file__).resolve().parent.parent / "dgtf_memory" / "app_conversation_state.json"


def empty_state():
    return {
        "version": VERSION,
        "main_session_id": "",
        "current_session_id": "",
        "selected_kind": "",
        "children": [],
        "pending_mode": "",
        "pending_target": None,
        "first_screen": False,
        "updated_at": time.time(),
    }


def load(path=None):
    p = Path(path or default_path())
    try:
        d = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(d, dict):
            return empty_state()
        base = empty_state()
        base.update(d)
        return normalize(base)
    except Exception:
        return empty_state()


def save(state, path=None):
    p = Path(path or default_path())
    state = normalize(state)
    state["version"] = VERSION
    state["updated_at"] = time.time()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(p.suffix + ".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)
    return state


def _index(name, fallback=0):
    digits = "".join(ch for ch in str(name or "") if ch.isdigit())
    try:
        return int(digits) if digits else int(fallback or 0)
    except Exception:
        return 0


def normalize(state):
    out = empty_state()
    out.update(state or {})
    rows = []
    seen = set()
    for item in (out.get("children") or []):
        if isinstance(item, str):
            item = {"session_id": item, "name": ""}
        if not isinstance(item, dict):
            continue
        sid = str(item.get("session_id") or "")
        if not sid or sid in seen:
            continue
        seen.add(sid)
        name = str(item.get("name") or "")
        idx = int(item.get("index") or 0) or _index(name, len(rows) + 1)
        if not name:
            name = "子" + str(idx)
        rows.append({"session_id": sid, "name": name, "index": idx})
    rows.sort(key=lambda x: (x["index"], x["session_id"]))
    out["children"] = rows
    main = str(out.get("main_session_id") or "")
    if main:
        out["children"] = [c for c in rows if c["session_id"] != main]
    out["pending_mode"] = str(out.get("pending_mode") or "")
    out["selected_kind"] = str(out.get("selected_kind") or "")
    out["current_session_id"] = str(out.get("current_session_id") or "")
    out["first_screen"] = bool(out.get("first_screen"))
    tgt = out.get("pending_target")
    out["pending_target"] = dict(tgt) if isinstance(tgt, dict) and tgt.get("sid") else None
    return out


def next_child_name(state):
    used = [_index(c.get("name"), c.get("index") or 0) for c in (state.get("children") or [])]
    n = max([int(x or 0) for x in used] + [0]) + 1
    return "子" + str(n), n


def register_child(state, sid, name=""):
    sid = str(sid or "")
    if not sid:
        return state
    rows = [c for c in (state.get("children") or []) if str(c.get("session_id")) != sid]
    if not name:
        name, idx = next_child_name(state)
    else:
        idx = _index(name, len(rows) + 1)
        used = {str(c.get("name")) for c in rows}
        if name in used:
            name, idx = next_child_name({"children": rows})
    rows.append({"session_id": sid, "name": str(name), "index": int(idx)})
    state["children"] = rows
    return normalize(state)


def child_kind(state, sid):
    sid = str(sid or "")
    if sid and sid == str(state.get("main_session_id") or ""):
        return "main"
    if sid and any(str(c.get("session_id")) == sid for c in (state.get("children") or [])):
        return "child"
    return ""


def child_name(state, sid):
    sid = str(sid or "")
    for c in (state.get("children") or []):
        if str(c.get("session_id")) == sid:
            return str(c.get("name") or "")
    return ""


def priority_children(state):
    """子1/子2 优先级再次互换：子1、子2、子3、子4……"""
    def rank(c):
        idx = int(c.get("index") or _index(c.get("name"), 0) or 0)
        if idx == 1:
            return 10
        if idx == 2:
            return 20
        return idx * 10
    return sorted(list(state.get("children") or []),
                  key=lambda c: (rank(c), int(c.get("index") or 0)))


def pick_target(state, mode, running):
    """纯决策：返回 {sid, kind, name} 或 None（None 表示调用方应新建）。"""
    main = str(state.get("main_session_id") or "")
    children = priority_children(state)
    running = set(str(x) for x in (running or []))
    cur = str(state.get("current_session_id") or "")
    cur_kind = str(state.get("selected_kind") or child_kind(state, cur))

    if mode == "complete":
        if main and main not in running:
            return {"sid": main, "kind": "main", "name": "主会话"}
        for c in children:
            sid = str(c.get("session_id") or "")
            if sid and sid not in running:
                return {"sid": sid, "kind": "child",
                        "name": str(c.get("name") or "")}
        return None

    if cur_kind == "main":
        # 主会话开新会话：跳过子1，优先空闲子2，再次子3……
        for c in children:
            sid = str(c.get("session_id") or "")
            if int(c.get("index") or 0) == 1:
                continue
            if sid and sid not in running:
                return {"sid": sid, "kind": "child",
                        "name": str(c.get("name") or "")}
        return None

    # 子会话开新会话：空闲主 → 子2 → 子1 → 子3…
    if main and main not in running:
        return {"sid": main, "kind": "main", "name": "主会话"}
    for c in children:
        sid = str(c.get("session_id") or "")
        if sid and sid not in running:
            return {"sid": sid, "kind": "child", "name": str(c.get("name") or "")}
    return None


def mark_new_chat(state, target):
    state["pending_mode"] = "newchat"
    state["pending_target"] = dict(target or {}) or None
    state["first_screen"] = True
    if target and target.get("sid"):
        state["current_session_id"] = str(target["sid"])
        state["selected_kind"] = str(target.get("kind") or child_kind(state, target["sid"]))
    return normalize(state)


def mark_complete(state):
    state["pending_mode"] = "complete"
    state["pending_target"] = None
    state["first_screen"] = True
    return normalize(state)


def mark_entered(state, target):
    state["pending_mode"] = ""
    state["pending_target"] = None
    state["first_screen"] = False
    if target and target.get("sid"):
        state["current_session_id"] = str(target["sid"])
        state["selected_kind"] = str(target.get("kind") or child_kind(state, target["sid"]))
    return normalize(state)


def migrate(main_session_id="", children=None):
    state = empty_state()
    state["main_session_id"] = str(main_session_id or "")
    for item in (children or []):
        if isinstance(item, str):
            item = {"session_id": item}
        if isinstance(item, dict):
            register_child(state, item.get("session_id"),
                           item.get("name") or "")
    return normalize(state)
