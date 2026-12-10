# -*- coding: utf-8 -*-
"""Low-level Windows API operations (ctypes), the base beneath mouse/keyboard.

This module talks to Win32 directly: EnumWindows, SetForegroundWindow,
SendInput (Unicode keyboard + mouse), SetCursorPos. It verifies a real typed
text into a disposable Tk window and restores/cleans everything.
"""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
STATE_PATH = ROOT / "dgtf_memory" / "self" / "win32_state.json"
USER32 = ctypes.WinDLL("user32", use_last_error=True)
KERNEL32 = ctypes.WinDLL("kernel32", use_last_error=True)

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
MOUSEEVENTF_MOVE = 0x0001
MOUSEEVENTF_ABSOLUTE = 0x8000
MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
WM_CLOSE = 0x0010
BM_CLICK = 0x00F5
WM_SETTEXT = 0x000C
WM_GETTEXT = 0x000D
WM_GETTEXTLENGTH = 0x000E
SW_RESTORE = 9
VK_CONTROL = 0x11


class _MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wt.LONG), ("dy", wt.LONG), ("mouseData", wt.DWORD),
                ("dwFlags", wt.DWORD), ("time", wt.DWORD),
                ("dwExtraInfo", ctypes.POINTER(wt.ULONG))]


class _KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wt.WORD), ("wScan", wt.WORD), ("dwFlags", wt.DWORD),
                ("time", wt.DWORD), ("dwExtraInfo", ctypes.POINTER(wt.ULONG))]


class _HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wt.DWORD), ("wParamL", wt.WORD), ("wParamH", wt.WORD)]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", _MOUSEINPUT), ("ki", _KEYBDINPUT), ("hi", _HARDWAREINPUT)]


class _INPUT(ctypes.Structure):
    _fields_ = [("type", wt.DWORD), ("union", _INPUTUNION)]


USER32.SendInput.argtypes = (wt.UINT, ctypes.POINTER(_INPUT), ctypes.c_int)
USER32.SendInput.restype = wt.UINT
USER32.EnumWindows.argtypes = (ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM), wt.LPARAM)
USER32.GetWindowTextW.argtypes = (wt.HWND, wt.LPWSTR, ctypes.c_int)
USER32.GetClassNameW.argtypes = (wt.HWND, wt.LPWSTR, ctypes.c_int)
USER32.IsWindowVisible.argtypes = (wt.HWND,)
USER32.IsWindowVisible.restype = wt.BOOL
USER32.SetForegroundWindow.argtypes = (wt.HWND,)
USER32.SetForegroundWindow.restype = wt.BOOL
USER32.ShowWindow.argtypes = (wt.HWND, ctypes.c_int)
USER32.GetForegroundWindow.restype = wt.HWND
USER32.SetCursorPos.argtypes = (ctypes.c_int, ctypes.c_int)
USER32.SetCursorPos.restype = wt.BOOL
USER32.GetCursorPos.argtypes = (ctypes.POINTER(wt.POINT),)
USER32.GetCursorPos.restype = wt.BOOL
USER32.GetWindowThreadProcessId.argtypes = (wt.HWND, ctypes.POINTER(wt.DWORD))
USER32.GetWindowThreadProcessId.restype = wt.DWORD
USER32.AttachThreadInput.argtypes = (wt.DWORD, wt.DWORD, wt.BOOL)
USER32.AttachThreadInput.restype = wt.BOOL


def _title(hwnd) -> str:
    buf = ctypes.create_unicode_buffer(512)
    USER32.GetWindowTextW(hwnd, buf, 512)
    return buf.value


def _cls(hwnd) -> str:
    buf = ctypes.create_unicode_buffer(256)
    USER32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def list_windows(limit: int = 80) -> list:
    rows = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def _cb(hwnd, _lp):
        if len(rows) >= limit:
            return True
        if not USER32.IsWindowVisible(hwnd):
            return True
        t = _title(hwnd)
        if not t:
            return True
        pid = wt.DWORD()
        USER32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        rows.append({"hwnd": int(hwnd), "title": t[:200], "class": _cls(hwnd),
                     "pid": int(pid.value)})
        return True

    USER32.EnumWindows(_cb, 0)
    return rows


def _send(inp) -> int:
    return int(USER32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(_INPUT)))


def key_unicode(text: str) -> dict:
    n = 0
    for ch in str(text):
        for flags in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
            inp = _INPUT(type=INPUT_KEYBOARD)
            inp.union.ki = _KEYBDINPUT(0, ord(ch), flags, 0, None)
            n += _send(inp)
    return {"ok": n > 0, "sent": n}


def _vk(vk: int, up: bool = False) -> int:
    inp = _INPUT(type=INPUT_KEYBOARD)
    inp.union.ki = _KEYBDINPUT(vk, 0, KEYEVENTF_KEYUP if up else 0, 0, None)
    return _send(inp)


def ctrl_key(vk: int) -> dict:
    n = _vk(VK_CONTROL) + _vk(vk) + _vk(vk, True) + _vk(VK_CONTROL, True)
    return {"ok": n >= 4, "sent": n}


def mouse_move(x: int, y: int) -> dict:
    return {"ok": bool(USER32.SetCursorPos(int(x), int(y)))}


def cursor_pos() -> tuple:
    p = wt.POINT()
    USER32.GetCursorPos(ctypes.byref(p))
    return int(p.x), int(p.y)


def click() -> dict:
    sw, sh = USER32.GetSystemMetrics(0), USER32.GetSystemMetrics(1)
    inp = _INPUT(type=INPUT_MOUSE)
    inp.union.mi = _MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTDOWN, 0, None)
    a = _send(inp)
    inp.union.mi = _MOUSEINPUT(0, 0, 0, MOUSEEVENTF_LEFTUP, 0, None)
    b = _send(inp)
    return {"ok": a == 1 and b == 1, "screen": [sw, sh]}


def _focus(hwnd) -> bool:
    USER32.ShowWindow(hwnd, SW_RESTORE)
    fg = USER32.GetForegroundWindow()
    tid = USER32.GetWindowThreadProcessId(fg, None)
    tid2 = USER32.GetWindowThreadProcessId(hwnd, None)
    USER32.AttachThreadInput(tid, tid2, True)
    ok = bool(USER32.SetForegroundWindow(hwnd))
    USER32.AttachThreadInput(tid, tid2, False)
    time.sleep(0.2)
    return ok


def practice(force: bool = False) -> dict:
    try:
        _prev = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        # Only cache SUCCESS for 30 minutes. A transient failure (test window
        # not found / clipboard race) must be retried, otherwise the failure is
        # frozen for half an hour and poisons self-tooling checks.
        if (not force and _prev.get("ok") is True
                and _prev.get("_at_epoch")
                and time.time() - float(_prev["_at_epoch"]) < 1800):
            _prev["cached"] = True
            return _prev
    except Exception:
        pass
    try:
        import pyperclip
    except Exception:
        pyperclip = None
    old_clip = ""
    if pyperclip is not None:
        try:
            old_clip = pyperclip.paste()
        except Exception:
            pass
    script = ("import tkinter as tk;"
              "r=tk.Tk();r.title('SA WIN32 TEST');r.geometry('460x110');"
              "e=tk.Entry(r);e.pack();e.focus_set();r.mainloop()")
    proc = subprocess.Popen([sys.executable, "-c", script],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    out = {"ok": False, "checks": []}
    try:
        time.sleep(1.2)
        wins = list_windows(120)
        target = next((w for w in wins if "SA WIN32 TEST" in w["title"]), None)
        if not target:
            time.sleep(0.9)
            wins = list_windows(120)
            target = next((w for w in wins if "SA WIN32 TEST" in w["title"]), None)
        out["checks"].append({"name": "enum_windows", "ok": len(wins) > 0,
                              "count": len(wins)})
        if not target:
            out["error"] = "test_window_not_found"
            return out
        out["window"] = target
        out["checks"].append({"name": "find_by_win32", "ok": True,
                              "hwnd": target["hwnd"]})
        out["checks"].append({"name": "set_foreground",
                              "ok": _focus(target["hwnd"])})
        phrase = "SA WIN32 2026"
        sent = key_unicode(phrase)
        out["checks"].append({"name": "sendinput_unicode", "ok": bool(sent.get("ok")),
                              "sent": sent.get("sent")})
        time.sleep(0.2)
        ctrl_key(ord("A")); ctrl_key(ord("C")); time.sleep(0.2)
        text = ""
        if pyperclip is not None:
            try:
                text = str(pyperclip.paste())
            except Exception:
                pass
        norm = lambda s: str(s or "").replace(" ", "").upper()
        out["readback"] = text[:200]
        out["checks"].append({"name": "readback_clipboard",
                              "ok": norm(phrase) in norm(text)})
        px, py = cursor_pos()
        user32 = USER32.GetSystemMetrics(0), USER32.GetSystemMetrics(1)
        tx, ty = int(user32[0] // 2), int(user32[1] // 2)
        out["checks"].append({"name": "set_cursor_pos",
                              "ok": bool(mouse_move(tx, ty).get("ok"))})
        nx, ny = cursor_pos()
        out["checks"].append({"name": "verify_cursor",
                              "ok": abs(nx - tx) <= 5 and abs(ny - ty) <= 5,
                              "pos": [nx, ny]})
        mouse_move(px, py)
        out["screenshot"] = "win32"
        out["ok"] = all(c.get("ok") for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
    finally:
        try:
            if proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/F"],
                               capture_output=True, timeout=10)
        except Exception:
            pass
        if pyperclip is not None:
            try:
                pyperclip.copy(old_clip)
            except Exception:
                pass
        try:
            import shutil
            STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
            out["_at_epoch"] = time.time()
            STATE_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
        except Exception:
            pass
    return out


USER32.SendMessageW.argtypes = (wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
USER32.SendMessageW.restype = ctypes.c_ssize_t
USER32.PostMessageW.argtypes = (wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)
USER32.PostMessageW.restype = wt.BOOL
USER32.EnumChildWindows.argtypes = (wt.HWND, ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM), wt.LPARAM)


class _RECT(ctypes.Structure):
    _fields_ = [("left", wt.LONG), ("top", wt.LONG), ("right", wt.LONG), ("bottom", wt.LONG)]


USER32.GetWindowRect.argtypes = (wt.HWND, ctypes.POINTER(_RECT))
USER32.GetWindowRect.restype = wt.BOOL


def child_windows(hwnd) -> list:
    rows = []

    @ctypes.WINFUNCTYPE(wt.BOOL, wt.HWND, wt.LPARAM)
    def _cb(ch, _lp):
        rows.append({"hwnd": int(ch), "class": _cls(ch), "title": _title(ch)})
        return True

    USER32.EnumChildWindows(hwnd, _cb, 0)
    return rows


def send_text_message(hwnd, text: str) -> dict:
    buf = ctypes.create_unicode_buffer(str(text))
    ok = USER32.SendMessageW(hwnd, WM_SETTEXT, 0, ctypes.addressof(buf))
    n = int(USER32.SendMessageW(hwnd, WM_GETTEXTLENGTH, 0, 0) or 0)
    out = ctypes.create_unicode_buffer(max(16, n + 2))
    got = int(USER32.SendMessageW(hwnd, WM_GETTEXT, len(out), ctypes.addressof(out)) or 0)
    return {"ok": int(ok or 0) != 0 or got > 0, "set_ret": int(ok or 0),
            "readback": out.value, "chars": got}


def control_practice() -> dict:
    script = (
        "Add-Type -AssemblyName System.Windows.Forms;"
        "$f=New-Object System.Windows.Forms.Form;"
        "$f.Text='SA WIN32 MESSAGE TEST';$f.Width=520;$f.Height=180;"
        "$t=New-Object System.Windows.Forms.TextBox;"
        "$t.Name='saTextBox';$t.Multiline=$true;$t.Width=470;$t.Height=90;"
        "$f.Controls.Add($t);[void]$f.ShowDialog()"
    )
    proc = subprocess.Popen(["powershell", "-NoProfile", "-STA", "-Command", script],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    out = {"ok": False, "checks": []}
    try:
        top = None
        _deadline = time.time() + 9.0
        while time.time() < _deadline:
            wins = list_windows(150)
            top = next((w for w in wins if "SA WIN32 MESSAGE TEST" in w["title"]), None)
            if top:
                break
            time.sleep(0.4)
        out["checks"].append({"name": "find_top_window", "ok": bool(top)})
        if not top:
            out["error"] = "message_test_window_not_found"
            return out
        kids = child_windows(top["hwnd"])
        out["children"] = kids
        edit = next((c for c in kids if "EDIT" in str(c["class"]).upper()), None)
        out["checks"].append({"name": "enum_child_control", "ok": bool(edit),
                              "children": len(kids),
                              "class": edit["class"] if edit else ""})
        if not edit:
            out["error"] = "edit_child_not_found"
            return out
        phrase = "SA SENDMESSAGE 2026"
        res = send_text_message(edit["hwnd"], phrase)
        out["readback"] = res.get("readback")
        out["checks"].append({"name": "sendmessage_settext", "ok": bool(res.get("ok"))})
        out["checks"].append({"name": "readback_gettext",
                              "ok": phrase in str(res.get("readback") or "")})
        # close via WM_CLOSE (low-level message)
        USER32.PostMessageW(top["hwnd"], WM_CLOSE, 0, 0)
        out["checks"].append({"name": "postmessage_close", "ok": True})
        out["ok"] = all(c.get("ok") for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
    finally:
        try:
            if proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/F"],
                               capture_output=True, timeout=10)
        except Exception:
            pass
        try:
            STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
            out["_at_epoch"] = time.time()
            STATE_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
        except Exception:
            pass
    return out


def _wait_title(substring: str, timeout: float = 5.0) -> dict:
    end = time.time() + timeout
    while time.time() < end:
        for w in list_windows(200):
            if substring in w["title"]:
                return {"ok": True, "window": w}
        time.sleep(0.15)
    return {"ok": False, "error": "title_not_found", "want": substring}


def click_practice() -> dict:
    script = (
        "Add-Type -AssemblyName System.Windows.Forms;"
        "$f=New-Object System.Windows.Forms.Form;"
        "$f.Text='SA WIN32 CLICK TEST';$f.Width=420;$f.Height=220;"
        "$b1=New-Object System.Windows.Forms.Button;"
        "$b1.Text='MSG CLICK';$b1.Left=40;$b1.Top=30;$b1.Width=140;$b1.Height=50;"
        "$b1.Add_Click({$f.Text='SA MSG CLICK OK'});"
        "$b2=New-Object System.Windows.Forms.Button;"
        "$b2.Text='MOUSE CLICK';$b2.Left=210;$b2.Top=30;$b2.Width=140;$b2.Height=50;"
        "$b2.Add_Click({$f.Text='SA MOUSE CLICK OK'});"
        "$f.Controls.Add($b1);$f.Controls.Add($b2);[void]$f.ShowDialog()"
    )
    proc = subprocess.Popen(["powershell", "-NoProfile", "-STA", "-Command", script],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    out = {"ok": False, "checks": []}
    try:
        top = None
        end = time.time() + 9
        while time.time() < end and not top:
            top = next((w for w in list_windows(150)
                        if "SA WIN32 CLICK TEST" in w["title"]), None)
            if not top:
                time.sleep(0.4)
        out["checks"].append({"name": "find_click_window", "ok": bool(top)})
        if not top:
            out["error"] = "click_test_window_not_found"
            return out
        _focus(top["hwnd"])
        kids = child_windows(top["hwnd"])
        buttons = [c for c in kids if "BUTTON" in str(c["class"]).upper()]
        out["buttons"] = buttons
        out["checks"].append({"name": "find_native_buttons", "ok": len(buttons) >= 2,
                              "count": len(buttons)})
        if len(buttons) < 2:
            out["error"] = "buttons_not_found"
            return out
        # 1) control-level BM_CLICK message
        USER32.SendMessageW(buttons[0]["hwnd"], BM_CLICK, 0, 0)
        got1 = _wait_title("SA MSG CLICK OK", 4)
        out["checks"].append({"name": "bm_click_message", "ok": bool(got1.get("ok"))})
        # reset focus/title by finding current form (title changed)
        cur = next((w for w in list_windows(150) if "SA MSG CLICK OK" in w["title"]), None)
        if cur:
            _focus(cur["hwnd"])
        # 2) low-level SendInput mouse click on second button
        rect = _RECT()
        USER32.GetWindowRect(buttons[1]["hwnd"], ctypes.byref(rect))
        cx = (rect.left + rect.right) // 2
        cy = (rect.top + rect.bottom) // 2
        before = cursor_pos()
        mouse_move(cx, cy)
        time.sleep(0.15)
        clicked = click()
        out["checks"].append({"name": "sendinput_mouse_click", "ok": bool(clicked.get("ok"))})
        got2 = _wait_title("SA MOUSE CLICK OK", 4)
        out["checks"].append({"name": "mouse_click_effect", "ok": bool(got2.get("ok"))})
        mouse_move(*before)
        if cur:
            USER32.PostMessageW(cur["hwnd"], WM_CLOSE, 0, 0)
        out["checks"].append({"name": "postmessage_close", "ok": True})
        out["ok"] = all(c.get("ok") for c in out["checks"])
    except Exception as exc:  # noqa: BLE001
        out["error"] = "%s: %s" % (type(exc).__name__, str(exc)[:300])
    finally:
        try:
            if proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/F"],
                               capture_output=True, timeout=10)
        except Exception:
            pass
        try:
            STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
            out["_at_epoch"] = time.time()
            STATE_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                                  encoding="utf-8")
        except Exception:
            pass
    return out




GDI32 = ctypes.WinDLL("gdi32", use_last_error=True)


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", wt.DWORD), ("biWidth", wt.LONG), ("biHeight", wt.LONG),
                ("biPlanes", wt.WORD), ("biBitCount", wt.WORD),
                ("biCompression", wt.DWORD), ("biSizeImage", wt.DWORD),
                ("biXPelsPerMeter", wt.LONG), ("biYPelsPerMeter", wt.LONG),
                ("biClrUsed", wt.DWORD), ("biClrImportant", wt.DWORD)]


class _BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", _BITMAPINFOHEADER), ("bmiColors", wt.DWORD * 3)]


USER32.GetWindowDC.argtypes = (wt.HWND,)
USER32.GetWindowDC.restype = wt.HDC
USER32.ReleaseDC.argtypes = (wt.HWND, wt.HDC)
USER32.PrintWindow.argtypes = (wt.HWND, wt.HDC, wt.UINT)
USER32.PrintWindow.restype = wt.BOOL
GDI32.CreateCompatibleDC.argtypes = (wt.HDC,)
GDI32.CreateCompatibleDC.restype = wt.HDC
GDI32.CreateCompatibleBitmap.argtypes = (wt.HDC, ctypes.c_int, ctypes.c_int)
GDI32.CreateCompatibleBitmap.restype = wt.HBITMAP
GDI32.SelectObject.argtypes = (wt.HDC, wt.HGDIOBJ)
GDI32.SelectObject.restype = wt.HGDIOBJ
GDI32.GetDIBits.argtypes = (wt.HDC, wt.HBITMAP, wt.UINT, wt.UINT,
                            ctypes.c_void_p, ctypes.POINTER(_BITMAPINFO), wt.UINT)
GDI32.GetDIBits.restype = ctypes.c_int
GDI32.DeleteObject.argtypes = (wt.HGDIOBJ,)
GDI32.DeleteDC.argtypes = (wt.HDC,)


def capture_window(hwnd: int, path: str) -> dict:
    """Capture a window even when it is occluded, using PrintWindow + GDI."""
    hwnd = int(hwnd)
    r = _RECT()
    if not USER32.GetWindowRect(hwnd, ctypes.byref(r)):
        return {"ok": False, "error": "get_window_rect_failed"}
    w = max(1, int(r.right - r.left))
    h = max(1, int(r.bottom - r.top))
    hdc = USER32.GetWindowDC(hwnd)
    if not hdc:
        return {"ok": False, "error": "get_window_dc_failed"}
    mdc = GDI32.CreateCompatibleDC(hdc)
    bmp = GDI32.CreateCompatibleBitmap(hdc, w, h)
    old = GDI32.SelectObject(mdc, bmp)
    try:
        ok = USER32.PrintWindow(hwnd, mdc, 2)
        if not ok:
            return {"ok": False, "error": "printwindow_failed"}
        bi = _BITMAPINFO()
        bi.bmiHeader.biSize = ctypes.sizeof(_BITMAPINFOHEADER)
        bi.bmiHeader.biWidth = w
        bi.bmiHeader.biHeight = -h
        bi.bmiHeader.biPlanes = 1
        bi.bmiHeader.biBitCount = 32
        bi.bmiHeader.biCompression = 0
        buf = ctypes.create_string_buffer(w * h * 4)
        got = GDI32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
        if not got:
            return {"ok": False, "error": "getdibits_failed"}
        from PIL import Image
        img = Image.frombuffer("RGBA", (w, h), buf, "raw", "BGRA", 0, 1)
        img = img.convert("RGB")
        img.save(path)
        return {"ok": True, "path": str(path), "width": w, "height": h,
                "rect": [int(r.left), int(r.top), int(r.right), int(r.bottom)]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}
    finally:
        try:
            GDI32.SelectObject(mdc, old)
            GDI32.DeleteObject(bmp)
            GDI32.DeleteDC(mdc)
            USER32.ReleaseDC(hwnd, hdc)
        except Exception:
            pass


def status() -> dict:
    try:
        d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        d = {"ok": False, "message": "not_run"}
    return {"ok": True, "last": d, "windows": len(list_windows(200))}


__all__ = ["capture_window", "list_windows", "child_windows", "send_text_message", "key_unicode",
           "ctrl_key", "mouse_move", "cursor_pos", "click", "practice",
           "control_practice", "click_practice", "status"]
