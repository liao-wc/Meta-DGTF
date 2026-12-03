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
        from dgtf_engine.sa.official_tools import ocr_text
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
    err = ""

    def _active_title() -> str:
        try:
            return str(getattr(_windows().getActiveWindow(), "title", "") or "")
        except Exception:  # noqa: BLE001
            return ""

    def _is_active() -> bool:
        cur = _active_title().lower()
        return bool(cur and t.lower() in cur)

    try:
        if getattr(match, "isMinimized", False):
            match.restore()
        match.activate()
        for _ in range(12):
            if _is_active():
                return {"ok": True, "title": str(match.title)[:160],
                        "active": True}
            time.sleep(0.05)
    except Exception as exc:  # noqa: BLE001
        err = "%s: %s" % (type(exc).__name__, str(exc)[:160])
    # pygetwindow 在前台锁/管理员窗口上会报 "Error code 0"，改用 Win32 API。
    try:
        import ctypes
        hwnd = int(getattr(match, "_hWnd", 0) or 0)
        if hwnd:
            u = ctypes.windll.user32
            u.ShowWindow(hwnd, 9)       # SW_RESTORE
            u.BringWindowToTop(hwnd)
            u.SetForegroundWindow(hwnd)
            try:
                u.SwitchToThisWindow(hwnd, True)
            except Exception:  # noqa: BLE001
                pass
            for _ in range(12):
                if _is_active():
                    return {"ok": True, "title": str(match.title)[:160],
                            "method": "win32", "active": True}
                time.sleep(0.05)
    except Exception as exc2:  # noqa: BLE001
        err = err or "%s: %s" % (type(exc2).__name__, str(exc2)[:160])
    return {"ok": False, "error": err or "focus_failed"}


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
    # 所有文本优先剪贴板粘贴：Windows 输入法/键盘布局下 typewrite 可能丢字或改字。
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


def _uia():
    import uiautomation as auto
    return auto


def _find_window(title: str):
    auto = _uia()
    t = str(title or "").strip()
    if not t:
        h = auto.GetForegroundWindow()
        try:
            return auto.ControlFromHandle(h)
        except Exception:
            return None
    try:
        return auto.WindowControl(searchDepth=1, RegexName=".*" + t + ".*")
    except Exception:
        return None


def ui_tree(window_title: str = "", depth: int = 4, limit: int = 300) -> dict:
    auto = _uia()
    win = _find_window(window_title)
    if win is None:
        return {"ok": False, "error": "window_not_found", "title": window_title}
    rows = []

    def walk(ctrl, level=0):
        if len(rows) >= max(10, min(600, int(limit or 300))):
            return
        name = str(getattr(ctrl, "Name", "") or "").strip()
        ctype = str(getattr(ctrl, "ControlTypeName", "") or "").strip()
        try:
            rect = ctrl.BoundingRectangle
            box = [int(rect.left), int(rect.top), int(rect.width()),
                   int(rect.height())]
        except Exception:
            box = [0, 0, 0, 0]
        if name or ctype in ("ButtonControl", "EditControl", "MenuItemControl",
                            "HyperlinkControl", "TabItemControl", "ListItemControl"):
            rows.append({"depth": level, "name": name[:200],
                         "type": ctype, "box": box,
                         "automation_id": str(getattr(ctrl, "AutomationId", "") or "")[:120],
                         "class": str(getattr(ctrl, "ClassName", "") or "")[:120]})
        if level >= max(1, min(10, int(depth or 4))):
            return
        try:
            children = ctrl.GetChildren()
        except Exception:
            children = []
        for ch in children:
            walk(ch, level + 1)

    walk(win, 0)
    return {"ok": True, "title": str(win.Name), "n": len(rows),
            "controls": rows}


def _find_controls(window_title, name, control_type=""):
    auto = _uia()
    win = _find_window(window_title)
    if win is None:
        return []
    want = str(name or "").strip().lower()
    wt = str(control_type or "").strip().lower()
    out = []

    def walk(ctrl, level=0):
        if len(out) >= 20 or level > 10:
            return
        try:
            n = str(ctrl.Name or "").strip()
            t = str(ctrl.ControlTypeName or "")
        except Exception:
            n, t = "", ""
        if ((not want or want in n.lower())
                and (not wt or wt in t.lower())):
            out.append(ctrl)
        try:
            children = ctrl.GetChildren()
        except Exception:
            children = []
        for ch in children:
            walk(ch, level + 1)

    walk(win)
    return out


def ui_click(window_title: str, name: str, control_type: str = "",
             index: int = 0) -> dict:
    controls = _find_controls(window_title, name, control_type)
    if not controls:
        return {"ok": False, "error": "control_not_found",
                "name": name, "window": window_title}
    ctrl = controls[max(0, min(len(controls) - 1, int(index or 0)))]
    label = str(ctrl.Name or "")[:160]
    try:
        ctrl.SetFocus()
    except Exception:
        pass
    _ctype = str(getattr(ctrl, "ControlTypeName", "") or "")
    if any(x in _ctype for x in ("Button", "MenuItem", "Hyperlink", "TabItem")):
        try:
            ctrl.GetInvokePattern().Invoke()
            return {"ok": True, "clicked": label, "method": "invoke"}
        except Exception:
            pass
    try:
        ctrl.Click(simulateMove=False)
        return {"ok": True, "clicked": label,
                "type": _ctype}
    except Exception:
        pass
    try:
        ctrl.GetInvokePattern().Invoke()
        return {"ok": True, "clicked": label, "method": "invoke"}
    except Exception:
        try:
            rect = ctrl.BoundingRectangle
            x = int(rect.left + rect.width() / 2)
            y = int(rect.top + rect.height() / 2)
            pg = _pyautogui()
            pg.click(x, y)
            return {"ok": True, "clicked": label, "method": "mouse",
                    "x": x, "y": y}
        except Exception as exc:  # noqa: BLE001
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200]), "name": label}


def ui_type(window_title: str, name: str, text: str,
            control_type: str = "") -> dict:
    controls = _find_controls(window_title, name, control_type)
    if not controls:
        return {"ok": False, "error": "control_not_found",
                "name": name, "window": window_title}
    ctrl = controls[0]
    label = str(ctrl.Name or "")[:120]
    txt = str(text or "")
    try:
        ctrl.GetValuePattern().SetValue(txt)
        return {"ok": True, "typed": label, "chars": len(txt),
                "method": "value_pattern"}
    except Exception:
        pass
    try:
        ctrl.Click(simulateMove=False)
        ctrl.SendKeys("{Ctrl}a" + txt.replace("{", "{{").replace("}", "}}"),
                      waitTime=0.05)
        return {"ok": True, "typed": label, "chars": len(txt),
                "method": "sendkeys"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (
            type(exc).__name__, str(exc)[:200]), "name": label}


def vision_locate(target: str, path: str = "", detail: str = "high") -> dict:
    """视觉定位：截图 + 视觉模型返回 0-1000 归一化框，转成实际像素坐标。"""
    import json as _json
    try:
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        cap = capture(path)
        if not cap.get("ok"):
            return cap
        prompt = (
            "只输出 JSON：{\"found\":true/false,\"x\":0-1000整数,"
            "\"y\":0-1000整数,\"width\":0-1000整数,\"height\":0-1000整数,"
            "\"label\":\"...\"}。x/y/width/height 都相对图像宽高归一化到 "
            "0-1000；x,y 是目标左上角。找不到时 found=false。目标："
            + str(target or "")[:600])
        c = OpenAICompatibleClient(timeout=90)
        raw = c.vision(prompt, image_paths=[cap["path"]], detail=detail)
        i = str(raw).find("{")
        obj, _ = _json.JSONDecoder().raw_decode(str(raw)[i:])
        W, H = int(cap["width"]), int(cap["height"])
        found = bool(obj.get("found"))
        x = int(float(obj.get("x") or 0) * W / 1000.0)
        y = int(float(obj.get("y") or 0) * H / 1000.0)
        w = int(float(obj.get("width") or 0) * W / 1000.0)
        h = int(float(obj.get("height") or 0) * H / 1000.0)
        return {"ok": True, "found": found, "x": x, "y": y,
                "width": w, "height": h,
                "center_x": int(x + w / 2), "center_y": int(y + h / 2),
                "label": str(obj.get("label") or "")[:200],
                "path": cap["path"], "image_width": W, "image_height": H,
                "raw": str(raw)[:1000]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                    str(exc)[:300])}


def vision_click(target: str, path: str = "") -> dict:
    r = vision_locate(target, path)
    if not r.get("ok") or not r.get("found"):
        return {"ok": False, "error": "target_not_found",
                "detail": r}
    pg = _pyautogui()
    pg.click(int(r["center_x"]), int(r["center_y"]))
    return {"ok": True, "clicked": r.get("label"), "x": r["center_x"],
            "y": r["center_y"], "path": r.get("path")}


def click_target(window: str, target: str, control_type: str = "") -> dict:
    """多策略点击目标：先 UIA 控件名，失败再视觉定位；失败回退坐标需显式提供。"""
    uia = ui_click(window, target, control_type)
    if uia.get("ok"):
        return {"ok": True, "method": "uia", "detail": uia}
    if window:
        try:
            focus_window(window)
        except Exception:
            pass
    vis = vision_click(target)
    if vis.get("ok"):
        return {"ok": True, "method": "vision", "detail": vis}
    return {"ok": False, "error": "target_not_found",
            "uia": uia, "vision": vis}
