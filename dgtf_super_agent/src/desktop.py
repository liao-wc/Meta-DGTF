# -*- coding: utf-8 -*-
"""桌面接管工具：截屏、OCR、窗口、鼠标、键盘、启动应用。

- 截图默认保存到 dgtf_memory/desktop/；
- 所有调用由 action_governor 做权限/确认/审计；
- pyautogui.FAILSAFE 保持 True：鼠标移到左上角可紧急中断。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SHOT_DIR = ROOT / "dgtf_memory" / "desktop"


def _out_dir():
    SHOT_DIR.mkdir(parents=True, exist_ok=True)
    return SHOT_DIR


def _pyautogui():
    import pyautogui
    pyautogui.FAILSAFE = True
    pyautogui.PAUSE = 0.15
    return pyautogui


def _windows():
    import pygetwindow as gw
    return gw


def capture(path: str = "") -> dict:
    pg = _pyautogui()
    p = Path(path).expanduser() if path else (
        _out_dir() / ("shot_%s.png" % time.strftime("%Y%m%d_%H%M%S")))
    if not p.is_absolute():
        p = ROOT / p
    p.parent.mkdir(parents=True, exist_ok=True)
    img = pg.screenshot()
    img.save(str(p))
    return {"ok": True, "path": str(p), "width": img.size[0],
            "height": img.size[1], "bytes": p.stat().st_size}


def ocr(path: str, max_chars: int = 60000) -> dict:
    try:
        from .official_tools import ocr_text
        text, status = ocr_text(str(path), max_chars=max_chars)
        return {"ok": bool(text), "text": text, "status": status}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                    str(exc)[:300])}


def list_windows(limit: int = 30) -> dict:
    gw = _windows()
    rows = []
    for w in gw.getAllWindows():
        try:
            title = str(w.title or "").strip()
            if not title:
                continue
            rows.append({"title": title[:160], "left": int(w.left),
                         "top": int(w.top), "width": int(w.width),
                         "height": int(w.height),
                         "visible": bool(w.visible),
                         "active": bool(w.isActive)})
        except Exception:
            continue
        if len(rows) >= max(1, min(80, int(limit or 30))):
            break
    return {"ok": True, "windows": rows, "n": len(rows)}


def focus_window(title: str) -> dict:
    gw = _windows()
    t = str(title or "").strip()
    if not t:
        return {"ok": False, "error": "title_required"}
    match = None
    for w in gw.getAllWindows():
        try:
            if t.lower() in str(w.title or "").lower():
                match = w
                break
        except Exception:
            continue
    if match is None:
        return {"ok": False, "error": "window_not_found", "title": t}
    try:
        if getattr(match, "isMinimized", False):
            match.restore()
        match.activate()
        return {"ok": True, "title": str(match.title)[:160]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                    str(exc)[:200])}


def close_window(title: str) -> dict:
    r = focus_window(title)
    if not r.get("ok"):
        return r
    try:
        gw = _windows()
        for w in gw.getAllWindows():
            if str(w.title or "") == str(r.get("title") or ""):
                w.close()
                return {"ok": True, "title": str(r.get("title"))}
        return {"ok": False, "error": "window_disappeared"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                    str(exc)[:200])}


def move(x: int, y: int, duration: float = 0.2) -> dict:
    pg = _pyautogui()
    pg.moveTo(int(x), int(y), duration=float(duration or 0.2))
    return {"ok": True, "x": int(x), "y": int(y)}


def click(x: int, y: int, button: str = "left", clicks: int = 1,
          interval: float = 0.15) -> dict:
    pg = _pyautogui()
    pg.click(x=int(x), y=int(y), clicks=max(1, min(3, int(clicks or 1))),
             interval=float(interval or 0.15), button=str(button or "left"))
    return {"ok": True, "x": int(x), "y": int(y), "button": button,
            "clicks": int(clicks or 1)}


def type_text(text: str, interval: float = 0.02) -> dict:
    pg = _pyautogui()
    txt = str(text or "")
    # 中文/空格/换行用剪贴板粘贴，避免 pyautogui 在 Windows 输入法下丢字。
    if any(ord(ch) > 127 for ch in txt) or any(ch.isspace() for ch in txt):
        try:
            import pyperclip
            pyperclip.copy(txt)
            pg.hotkey("ctrl", "v")
            return {"ok": True, "chars": len(txt), "head": txt[:120],
                    "method": "clipboard"}
        except Exception:
            pass
    pg.typewrite(txt, interval=float(interval or 0.02))
    return {"ok": True, "chars": len(txt), "head": txt[:120],
            "method": "typewrite"}


def hotkey(keys) -> dict:
    pg = _pyautogui()
    seq = [str(k).strip().lower() for k in (keys or []) if str(k).strip()]
    if not seq:
        return {"ok": False, "error": "keys_required"}
    pg.hotkey(*seq)
    return {"ok": True, "keys": seq}


def scroll(amount: int) -> dict:
    pg = _pyautogui()
    pg.scroll(int(amount or 0))
    return {"ok": True, "amount": int(amount or 0)}


def launch(app: str) -> dict:
    cmd = str(app or "").strip()
    if not cmd:
        return {"ok": False, "error": "app_required"}
    try:
        subprocess.Popen(cmd, shell=True, cwd=str(ROOT),
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return {"ok": True, "launched": cmd}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                    str(exc)[:200])}


__all__ = ["capture", "ocr", "list_windows", "focus_window", "close_window",
           "move", "click", "type_text", "hotkey", "scroll", "launch"]
