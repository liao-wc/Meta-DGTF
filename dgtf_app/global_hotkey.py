# -*- coding: utf-8 -*-
"""App 运行期间的 Windows 全局截图热键。

不依赖浏览器焦点：由 App 服务进程注册 Ctrl+Alt+A，触发系统截图/选区工具。
"""
from __future__ import annotations
import ctypes
import ctypes.wintypes
import json
import os
import subprocess
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATUS = ROOT / "dgtf_memory" / "global_hotkey.json"
HOTKEY_ID = 0xD67F
MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
VK_A = 0x41
WM_HOTKEY = 0x0312


def _status(data):
    try:
        STATUS.parent.mkdir(parents=True, exist_ok=True)
        STATUS.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def trigger_screenshot():
    """触发系统截图/选区；优先 Windows 自带 ms-screenclip。"""
    errors = []
    try:
        os.startfile("ms-screenclip:")  # type: ignore[attr-defined]
        return {"ok": True, "tool": "ms-screenclip"}
    except Exception as e:
        errors.append("ms-screenclip: %s" % e)
    for exe in (Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/WindowsApps/SnippingTool.exe",
                Path("C:/Windows/System32/SnippingTool.exe")):
        try:
            if exe.is_file():
                subprocess.Popen([str(exe), "/clip"], close_fds=True)
                return {"ok": True, "tool": "SnippingTool:/clip"}
        except Exception as e:
            errors.append("%s: %s" % (exe, e))
    return {"ok": False, "error": "; ".join(errors)}


def start():
    if os.name != "nt":
        _status({"registered": False, "reason": "not_windows"})
        return False
    _status({"registered": False, "reason": "starting", "at": time.time()})
    def loop():
        user32 = ctypes.windll.user32
        ok = user32.RegisterHotKey(None, HOTKEY_ID, MOD_CONTROL | MOD_ALT, VK_A)
        if not ok:
            _status({"registered": False, "reason": "register_failed", "at": time.time()})
            return
        _status({"registered": True, "hotkey": "Ctrl+Alt+A", "at": time.time()})
        try:
            msg = ctypes.wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY and msg.wParam == HOTKEY_ID:
                    res = trigger_screenshot()
                    _status({"registered": True, "hotkey": "Ctrl+Alt+A",
                             "last_trigger": time.time(), "last_result": res})
        finally:
            try:
                user32.UnregisterHotKey(None, HOTKEY_ID)
            except Exception:
                pass
    threading.Thread(target=loop, name="dgtf-global-hotkey", daemon=True).start()
    return True
