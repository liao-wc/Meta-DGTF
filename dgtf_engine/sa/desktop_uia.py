# -*- coding: utf-8 -*-
"""Windows UI Automation desktop control (scoped by window title)."""
import time

import json
import shlex
import subprocess

from dgtf_engine.sa import computer_use as _cu

OWNED = _cu.ROOT / "dgtf_memory" / "autonomy" / "uia_owned_windows.json"


def _owned_load():
    try:
        return json.loads(OWNED.read_text(encoding="utf-8"))
    except Exception:
        return {}


def _owned_save(d):
    OWNED.parent.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(d, ensure_ascii=False, indent=1) + chr(10)
    OWNED.write_text(payload, encoding="utf-8")


def owned_status(window=""):
    d = _owned_load()
    if window:
        s = str(window).lower()
        return {k: v for k, v in d.items()
                if s in str((v or {}).get("name") or "").lower()}
    return d


def uia_open_app(command, window_hint="", timeout_s=12):
    cmd = shlex.split(str(command or ""))
    if not cmd:
        return {"ok": False, "error": "command_required"}
    before = set()
    for w in _windows(""):
        try:
            if w.Name:
                before.add(str(w.Name))
        except Exception:
            pass
    try:
        proc = subprocess.Popen(cmd, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200])}
    deadline = time.time() + max(2, int(timeout_s))
    found = None
    while time.time() < deadline:
        for w in _windows(window_hint or ""):
            try:
                name = str(w.Name or "")
            except Exception:
                continue
            if name and name not in before:
                found = w
                break
        if found is not None:
            break
        time.sleep(0.5)
    if found is None:
        try:
            proc.terminate()
        except Exception:
            pass
        return {"ok": False, "error": "new_window_not_found",
                "hint": window_hint, "existing": sorted(before)[:20]}
    name = str(found.Name)
    try:
        hwnd = int(found.NativeWindowHandle)
    except Exception:
        hwnd = 0
    d = _owned_load()
    d[str(hwnd)] = {"name": name, "pid": proc.pid,
                    "created": time.strftime("%Y-%m-%dT%H:%M:%S"),
                    "hint": window_hint}
    _owned_save(d)
    _cu._audit("uia_open_app", window=name, pid=proc.pid,
               command=str(command)[:200])
    return {"ok": True, "window": name, "pid": proc.pid, "hwnd": hwnd,
            "owned": True, "command": str(command)}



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


def uia_close(window="", dry_run=True, owned_only=True, allow_existing=False):
    win = _find_window(window)
    hwnd0 = 0
    if win is not None:
        try:
            hwnd0 = int(win.NativeWindowHandle)
        except Exception:
            hwnd0 = 0
    if win is not None and owned_only and not allow_existing:
        owned = _owned_load()
        if str(hwnd0) not in owned:
            return {"ok": False, "error": "window_not_owned",
                    "window": str(win.Name or ""), "hwnd": hwnd0,
                    "hint": "use uia_open_app first or allow_existing=true"}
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
        if out.get("closed") and hwnd0:
            owned = _owned_load()
            if str(hwnd0) in owned:
                owned.pop(str(hwnd0), None)
                _owned_save(owned)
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
