# -*- coding: utf-8 -*-
"""Browser MCP bridge for the already logged-in Edge.

Uses the local WorkBuddy browser-use MCP server (stdio) to claim the existing
creator-center tab, read its visible DOM and operate it without OCR clicks.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import threading
import time
from pathlib import Path

from dgtf_engine.sa.mcp_client import MCPClient

EXE = Path(os.path.expanduser(
    "~/.workbuddy/plugins/cache/workbuddy-browser-use/browser-use/"
    "1.2.1/bin/browser-mcp.exe"))


def available() -> dict:
    return {"ok": EXE.is_file(), "exe": str(EXE)}


def _client(timeout: int = 60) -> MCPClient:
    return MCPClient("browser", [str(EXE)], timeout=timeout)


_SESSION = {"client": None, "lock": threading.Lock(), "tab_id": 1}


def _ensure_edge(wait: float = 4.0) -> None:
    """浏览器 MCP 没有可接管窗口时，真实拉起 Edge 再重试。"""
    try:
        subprocess.Popen(["cmd", "/c", "start", "", "msedge.exe",
                          "about:blank"], shell=False,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception:  # noqa: BLE001
        pass
    time.sleep(max(1.0, float(wait)))


def _tab(tab_id=None) -> int:
    try:
        return int(tab_id or _SESSION.get("tab_id") or 1)
    except Exception:  # noqa: BLE001
        return 1


def _session_call(tool: str, args=None, timeout: int = 60,
                  max_chars: int = 12000) -> dict:
    """复用同一个浏览器 MCP 连接，使受控标签在多次工具调用间保持。"""
    with _SESSION["lock"]:
        c = _SESSION.get("client")
        try:
            if c is None:
                c = _client(timeout)
                c.start()
                _SESSION["client"] = c
            r = c.call_tool(tool, args or {}, max_chars=max_chars)
            return {"ok": bool(r.get("ok")), "tool": tool,
                    "result": _parse(r), "raw": r.get("output", "")[:6000]}
        except Exception as exc:  # noqa: BLE001
            try:
                if c is not None:
                    c.close()
            except Exception:
                pass
            _SESSION["client"] = None
            return {"ok": False, "tool": tool,
                    "error": type(exc).__name__ + ": " + str(exc)[:300]}


def close_session() -> None:
    with _SESSION["lock"]:
        c = _SESSION.get("client")
        _SESSION["client"] = None
        if c is not None:
            try:
                c.close()
            except Exception:  # noqa: BLE001
                pass


def _parse(r: dict):
    try:
        d = json.loads(r.get("output") or "{}")
        return d.get("result", d)
    except Exception:
        return r.get("output")


def call(tool: str, args=None, timeout: int = 60) -> dict:
    c = _client(timeout)
    try:
        c.start()
        r = c.call_tool(tool, args or {})
        return {"ok": bool(r.get("ok")), "tool": tool,
                "result": _parse(r), "raw": r.get("output", "")[:6000]}
    finally:
        c.close()


def browsers() -> dict:
    c = _client(40)
    try:
        tools = c.start()
        names = [t.get("name") for t in tools]
        r = c.call_tool("browsers_list", {})
        return {"ok": bool(r.get("ok")), "tools": names,
                "browsers": _parse(r)}
    finally:
        c.close()


def creator_tab() -> dict:
    """Observe user tabs, claim the creator-center tab, return it."""
    c = _client(60)
    try:
        c.start()
        r = c.call_tool("user_open_tabs", {"browser_id": 1})
        tabs = _parse(r) or []
        if isinstance(tabs, dict):
            tabs = tabs.get("tabs") or []
        tab = next((x for x in tabs
                    if "creator.douyin.com" in str(x.get("url") or "")), None)
        if not tab:
            return {"ok": False, "error": "creator_tab_not_found", "tabs": tabs}
        tid = int(tab.get("tab_id"))
        cl = c.call_tool("tabs_claim", {"browser_id": 1, "tab_id": tid})
        if not cl.get("ok"):
            return {"ok": False, "error": "claim_failed", "raw": cl.get("output")}
        return {"ok": True, "browser_id": 1, "tab_id": tid,
                "title": tab.get("title"), "url": tab.get("url")}
    finally:
        c.close()


def _claim_in(c: MCPClient) -> dict:
    r = c.call_tool("user_open_tabs", {"browser_id": 1})
    tabs = _parse(r) or []
    if isinstance(tabs, dict):
        tabs = tabs.get("tabs") or []
    tab = next((x for x in tabs
                if "creator.douyin.com" in str(x.get("url") or "")), None)
    if not tab:
        return {"ok": False, "error": "creator_tab_not_found"}
    tid = int(tab.get("tab_id"))
    cl = c.call_tool("tabs_claim", {"browser_id": 1, "tab_id": tid})
    if not cl.get("ok"):
        return {"ok": False, "error": "claim_failed", "raw": cl.get("output")}
    return {"ok": True, "browser_id": 1, "tab_id": tid,
            "title": tab.get("title"), "url": tab.get("url")}


def creator_dom() -> dict:
    c = _client(60)
    try:
        c.start()
        tab = _claim_in(c)
        if not tab.get("ok"):
            return tab
        r = c.call_tool("dom_cua_get_visible_dom",
                        {"browser_id": 1, "tab_id": tab["tab_id"]})
        return {"ok": bool(r.get("ok")), "result": _parse(r), "raw": r.get("output", "")[:12000]}
    finally:
        c.close()


def creator_click(node_id: str) -> dict:
    c = _client(60)
    try:
        c.start()
        tab = _claim_in(c)
        if not tab.get("ok"):
            return tab
        r = c.call_tool("dom_cua_click", {"browser_id": 1,
                                          "tab_id": tab["tab_id"],
                                          "node_id": str(node_id)})
        return {"ok": bool(r.get("ok")), "result": _parse(r), "raw": r.get("output", "")[:3000]}
    finally:
        c.close()


def creator_type(text: str) -> dict:
    c = _client(60)
    try:
        c.start()
        tab = _claim_in(c)
        if not tab.get("ok"):
            return tab
        r = c.call_tool("dom_cua_type", {"browser_id": 1,
                                         "tab_id": tab["tab_id"],
                                         "text": str(text)})
        return {"ok": bool(r.get("ok")), "result": _parse(r), "raw": r.get("output", "")[:3000]}
    finally:
        c.close()




def creator_click_text(text: str, timeout: int = 60) -> dict:
    """Capture DOM and click the node whose visible text exactly contains text, in one session."""
    import re
    c = _client(timeout)
    try:
        c.start()
        tab = _claim_in(c)
        if not tab.get("ok"):
            return tab
        r = c.call_tool("dom_cua_get_visible_dom",
                        {"browser_id": 1, "tab_id": tab["tab_id"]})
        d = _parse(r) or {}
        snap = str((d or {}).get("snapshot") or "")
        target = None
        for m in re.finditer(r"<[^>]*node_id=(\d+)[^>]*>(.*?)</[^>]+>", snap, re.S):
            body = re.sub(r"<[^>]+>", "", m.group(2)).strip()
            if text and text in body:
                target = m.group(1)
                break
        if not target:
            return {"ok": False, "error": "text_not_found", "text": text,
                    "snapshot": snap[:1600]}
        r2 = c.call_tool("dom_cua_click", {"browser_id": 1,
                                           "tab_id": tab["tab_id"],
                                           "node_id": target})
        return {"ok": bool(r2.get("ok")), "node_id": target, "text": text,
                "result": _parse(r2), "raw": r2.get("output", "")[:3000]}
    finally:
        c.close()


def page_click_text(text: str, browser_id: int = 1,
                    tab_id: int = None) -> dict:
    """Click the current page node whose visible text contains text."""
    import re as _re
    _session_call("tabs_get", {"browser_id": browser_id,
                               "tab_id": _tab(tab_id)})
    d = dom(browser_id=browser_id, tab_id=tab_id)
    res = d.get("result") if isinstance(d.get("result"), dict) else {}
    snap = str(res.get("snapshot") or "")
    target = None
    for ln in snap.splitlines():
        if not text or text not in ln:
            continue
        m = _re.search(r"node_id=(\d+)", ln)
        if m:
            target = m.group(1)
            break
    if not target:
        return {"ok": False, "tool": "page_click_text",
                "result": "text not found", "snapshot": snap[:800]}
    r = click(target, browser_id=browser_id, tab_id=tab_id)
    r = dict(r)
    r["node_id"] = target
    return r


def page_keypress(keys, browser_id: int = 1, tab_id: int = None,
                  use_dom: bool = False) -> dict:
    """Send keys to the current page tab without clicking/screenshotting.

    Used for automation that must not depend on post-click page transitions.
    No retry: caller decides whether a repeat is safe.
    """
    if isinstance(keys, str):
        keys = [keys]
    seq = [str(k) for k in (keys or []) if str(k).strip()]
    if not seq:
        return {"ok": False, "tool": "page_keypress",
                "result": "keys_required"}
    tid = _tab(tab_id)
    _session_call("tabs_get", {"browser_id": browser_id, "tab_id": tid})
    tool = "dom_cua_keypress" if use_dom else "cua_keypress"
    r = _session_call(tool, {"browser_id": browser_id, "tab_id": tid,
                             "keys": seq})
    out = dict(r)
    out.setdefault("tool", tool)
    out["keys"] = seq
    out["tab_id"] = tid
    return out


def tabs_recover(browser_id: int = 1) -> dict:
    """Re-select the active tab and return the current tab list.

    Best-effort recovery after a page-transition timeout; never sends input.
    """
    out = {"ok": False, "tool": "tabs_recover"}
    try:
        lst = _session_call("tabs_list", {"browser_id": browser_id})
        out["tabs"] = lst
        out["ok"] = bool(lst.get("ok"))
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:200])
        return out
    try:
        _session_call("tabs_get", {"browser_id": browser_id,
                                   "tab_id": _tab(None)})
        out["selected"] = True
    except Exception:  # noqa: BLE001
        out["selected"] = False
    return out


def goto(url: str, browser_id: int = 1, tab_id: int = None) -> dict:
    tab_id = _tab(tab_id)
    r = _session_call("tab_goto", {"browser_id": browser_id, "tab_id": tab_id,
                                   "url": str(url)})
    if not r.get("ok"):
        # 新 MCP 会话没有既有标签/窗口时，新建受控标签；
        # 完全没有 Edge 窗口时先真实拉起 Edge，再重试一次。
        _msg = str(r.get("result") or r.get("raw") or "")
        if ("does not exist" in _msg or "No current window" in _msg
                or "is not available" in _msg):
            if "No current window" in _msg or "is not available" in _msg:
                _ensure_edge()
            r2 = _session_call("tabs_new", {"browser_id": browser_id,
                                            "url": str(url)})
            _m2 = str(r2.get("result") or r2.get("raw") or "")
            if (not r2.get("ok")
                    and ("No current window" in _m2
                         or "is not available" in _m2)):
                _ensure_edge()
                r2 = _session_call("tabs_new", {"browser_id": browser_id,
                                                "url": str(url)})
            if r2.get("ok"):
                out = dict(r2)
                out["opened_by"] = "tabs_new"
                r = out
            else:
                r = r2
    if r.get("ok"):
        try:
            res = r.get("result") or {}
            if res.get("tab_id"):
                _SESSION["tab_id"] = int(res["tab_id"])
        except Exception:  # noqa: BLE001
            pass
        # ★ 让新建/受控标签成为 selected=true；否则 dom_cua 可见 DOM 为空。
        try:
            _session_call("tabs_get", {"browser_id": browser_id,
                                       "tab_id": _tab(None)})
        except Exception:  # noqa: BLE001
            pass
        try:
            f = _session_call("tab_focus", {"browser_id": browser_id,
                                            "tab_id": _tab(None)})
            r = dict(r)
            r["focused"] = bool(f.get("ok"))
        except Exception:  # noqa: BLE001
            pass
    return r


def tabs(browser_id: int = 1) -> dict:
    return _session_call("tabs_list", {"browser_id": browser_id})


def new_tab(url: str, browser_id: int = 1) -> dict:
    r = _session_call("tabs_new", {"browser_id": browser_id, "url": str(url)})
    if r.get("ok"):
        try:
            res = r.get("result") or {}
            if res.get("tab_id"):
                _SESSION["tab_id"] = int(res["tab_id"])
                _session_call("tab_focus", {"browser_id": browser_id,
                                            "tab_id": int(res["tab_id"])})
            r = dict(r)
            r["current_tab"] = _SESSION["tab_id"]
        except Exception:  # noqa: BLE001
            pass
    return r


def close_tab(tab_id: int = None, browser_id: int = 1) -> dict:
    tid = _tab(tab_id)
    r = _session_call("tabs_close", {"browser_id": browser_id,
                                     "tab_id": tid})
    if r.get("ok") and tid == _SESSION.get("tab_id"):
        _SESSION["tab_id"] = 1
    return r


def screenshot(path: str, browser_id: int = 1, tab_id: int = None,
               full_page: bool = False, fmt: str = "png") -> dict:
    r = _session_call("tab_screenshot", {
        "browser_id": browser_id, "tab_id": _tab(tab_id),
        "format": fmt, "full_page": bool(full_page)}, max_chars=8_000_000)
    if not r.get("ok"):
        return r
    try:
        res = r.get("result")
        if isinstance(res, str):
            res = json.loads(res)
        data = ""
        if isinstance(res, dict):
            data = str(res.get("data") or "")
        if not data:
            return {"ok": False, "tool": "tab_screenshot",
                    "error": "no_image_data"}
        raw = base64.b64decode(data)
        dst = Path(path)
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(raw)
        return {"ok": True, "tool": "tab_screenshot", "path": str(dst),
                "bytes": len(raw)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "tool": "tab_screenshot",
                "error": type(exc).__name__ + ": " + str(exc)[:300]}


def url(browser_id: int = 1, tab_id: int = None) -> dict:
    return _session_call("tab_url", {"browser_id": browser_id,
                                     "tab_id": _tab(tab_id)})


def dom(browser_id: int = 1, tab_id: int = None) -> dict:
    return _session_call("dom_cua_get_visible_dom",
                         {"browser_id": browser_id, "tab_id": _tab(tab_id)})


def click(node_id: str, browser_id: int = 1, tab_id: int = None) -> dict:
    return _session_call("dom_cua_click",
                         {"browser_id": browser_id, "tab_id": _tab(tab_id),
                          "node_id": str(node_id)})


def type_text(text: str, browser_id: int = 1, tab_id: int = None) -> dict:
    return _session_call("dom_cua_type",
                         {"browser_id": browser_id, "tab_id": _tab(tab_id),
                          "text": str(text)})


def status() -> dict:
    try:
        b = browsers()
        if not b.get("ok"):
            return {"ok": False, "error": "mcp_browser_unavailable", "raw": b}
        out = {"ok": True, "exe": str(EXE), "browsers": b.get("browsers"),
               "tool_count": len(b.get("tools") or [])}
        return out
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


__all__ = ["available", "call", "browsers", "creator_tab", "creator_dom",
           "creator_click", "creator_click_text", "creator_type", "goto", "dom", "click",
           "type_text", "page_keypress", "tabs_recover", "status", "EXE"]
