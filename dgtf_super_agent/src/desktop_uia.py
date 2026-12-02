# -*- coding: utf-8 -*-
"""Windows UI Automation desktop control (scoped by window title)."""
import time

from dgtf_super_agent.src import computer_use as _cu


def _root():
    import uiautomation as auto
    return auto, auto.GetRootControl()


def _windows(substr=""):
    auto, root = _root()
    out = []
    s = str(substr or "").lower()
    for w in root.GetChildren():
        try:
            if not w.Name:
                continue
            if s and s not in str(w.Name).lower():
                continue
            out.append(w)
        except Exception:
            pass
    return out


def _find_window(substr=""):
    wins = _windows(substr)
    if not wins:
        return None
    return wins[0]


def _walk(ctrl, depth=8, out=None):
    if out is None:
        out = []
    if depth <= 0:
        return out
    try:
        for ch in ctrl.GetChildren():
            out.append(ch)
            _walk(ch, depth - 1, out)
    except Exception:
        pass
    return out


def _find_button(win, name):
    target = str(name or "").strip().lower()
    for ch in _walk(win, 8):
        try:
            if ch.ControlTypeName != "ButtonControl" or not ch.Name:
                continue
            n = str(ch.Name).strip().lower()
            if n == target or target in n:
                return ch
        except Exception:
            pass
    return None


def _texts(win):
    out = []
    for ch in _walk(win, 8):
        try:
            if ch.ControlTypeName in ("TextControl", "EditControl") and ch.Name:
                out.append(str(ch.Name))
        except Exception:
            pass
    return out




def uia_type(text, window="", dry_run=True):
    win = _find_window(window)
    if win is None:
        return {"ok": False, "error": "window_not_found", "window": window}
    win_name = str(win.Name or "")
    _cu._audit("uia_type_locate", window=win_name,
               chars=len(str(text or "")), dry_run=bool(dry_run))
    out = {"ok": True, "window": win_name, "dry_run": bool(dry_run)}
    if dry_run:
        return out
    if not _cu._click_allowed():
        out.update({"ok": False, "error": "desktop_click_disabled"})
        return out
    try:
        win.SendKeys(str(text or ""), waitTime=0.15)
        time.sleep(0.5)
        out["typed"] = True
        out["texts"] = _texts(win)[:20]
        _cu._audit("uia_type", window=str(win.Name),
                   chars=len(str(text or "")))
        return out
    except Exception as exc:
        out.update({"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:160])})
        return out


def uia_close(window="", dry_run=True):
    win = _find_window(window)
    if win is None:
        return {"ok": True, "closed": False,
                "detail": "window_not_found_or_already_closed",
                "window": window}
    win_name = str(win.Name or "")
    _cu._audit("uia_close_locate", window=win_name,
               dry_run=bool(dry_run))
    out = {"ok": True, "window": str(win.Name), "dry_run": bool(dry_run)}
    if dry_run:
        return out
    if not _cu._click_allowed():
        out.update({"ok": False, "error": "desktop_click_disabled"})
        return out
    err = ""
    try:
        try:
            win.GetWindowPattern().Close()
        except Exception:
            try:
                win.Close()
            except Exception as exc:
                err = "%s: %s" % (type(exc).__name__, str(exc)[:160])
        time.sleep(0.8)
        still = _find_window(window)
        out["closed"] = still is None
        out["ok"] = bool(out["closed"])
        if not out["closed"]:
            out["error"] = err or "window_still_open"
        _cu._audit("uia_close", window=win_name,
                   closed=bool(out["closed"]))
        return out
    except Exception as exc:
        out.update({"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:160])})
        return out


def uia_read(window="", max_items=40):
    win = _find_window(window)
    if win is None:
        return {"ok": False, "error": "window_not_found", "window": window}
    return {"ok": True, "window": str(win.Name),
            "texts": _texts(win)[:max_items]}


def uia_click(name, window="", dry_run=True):
    win = _find_window(window)
    if win is None:
        return {"ok": False, "error": "window_not_found", "window": window}
    btn = _find_button(win, name)
    if btn is None:
        return {"ok": False, "error": "button_not_found", "target": name,
                "window": str(win.Name)}
    try:
        rect = btn.BoundingRectangle
        coords = [rect.left, rect.top, rect.right, rect.bottom]
    except Exception:
        coords = None
    out = {"ok": True, "window": str(win.Name), "button": str(btn.Name),
           "coords": coords, "dry_run": bool(dry_run)}
    _cu._audit("uia_locate", target=name, window=str(win.Name),
               button=str(btn.Name), dry_run=bool(dry_run))
    if dry_run:
        return out
    if not _cu._click_allowed():
        out.update({"ok": False, "error": "desktop_click_disabled"})
        return out
    try:
        try:
            btn.GetInvokePattern().Invoke()
        except Exception:
            btn.Click()
        time.sleep(0.5)
        out["clicked"] = True
        out["texts"] = _texts(win)[:20]
        _cu._audit("uia_click", target=name, window=str(win.Name),
                   button=str(btn.Name))
        return out
    except Exception as exc:
        out.update({"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:160])})
        return out
