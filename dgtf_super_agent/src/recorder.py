# -*- coding: utf-8 -*-
"""桌面操作录制/回放：pynput 全局监听 → JSON → pyautogui 回放。"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REC_DIR = ROOT / "dgtf_memory" / "desktop" / "recordings"
_LOCK = threading.RLock()
_STATE = {"recording": False, "events": [], "start": 0.0, "listeners": [],
          "name": "", "captured": 0}

_KEYMAP = {
    "Key.ctrl": "ctrl", "Key.ctrl_l": "ctrl", "Key.ctrl_r": "ctrl",
    "Key.shift": "shift", "Key.shift_l": "shift", "Key.shift_r": "shift",
    "Key.alt": "alt", "Key.alt_l": "alt", "Key.alt_r": "alt",
    "Key.enter": "enter", "Key.space": "space", "Key.tab": "tab",
    "Key.esc": "esc", "Key.backspace": "backspace", "Key.delete": "delete",
    "Key.up": "up", "Key.down": "down", "Key.left": "left", "Key.right": "right",
    "Key.home": "home", "Key.end": "end", "Key.page_up": "pageup",
    "Key.page_down": "pagedown", "Key.esc": "esc",
}


def _keyname(k):
    s = str(k)
    # pynput 在 Ctrl+字母时给的是控制字符（ = Ctrl+V），转回字母。
    if s.startswith("'") and s.endswith("'") and "\\x" in s:
        try:
            ch = s.strip("'")
            if ch.startswith("\\x") and len(ch) >= 4:
                return chr(int(ch[2:4], 16) + 96)
        except Exception:
            pass
    if s in _KEYMAP:
        return _KEYMAP[s]
    if s.startswith("Key."):
        s = s[4:]
    if len(s) == 1:
        return s
    return s.lower()


def _record(ev):
    with _LOCK:
        if not _STATE["recording"]:
            return
        ev["t"] = round(time.time() - _STATE["start"], 3)
        _STATE["events"].append(ev)
        _STATE["captured"] += 1


def start(name: str = "") -> dict:
    global _STATE
    from pynput import keyboard, mouse
    with _LOCK:
        if _STATE["recording"]:
            return {"ok": False, "error": "already_recording"}
        _STATE = {"recording": True, "events": [], "start": time.time(),
                  "listeners": [], "name": str(name or "")[:80],
                  "captured": 0}
        rec = _record

        def on_move(x, y):
            rec({"type": "move", "x": int(x), "y": int(y)})

        def on_click(x, y, button, pressed):
            rec({"type": "click", "x": int(x), "y": int(y),
                 "button": str(button).split(".")[-1], "pressed": bool(pressed)})

        def on_scroll(x, y, dx, dy):
            rec({"type": "scroll", "x": int(x), "y": int(y),
                 "dx": int(dx), "dy": int(dy)})

        def on_press(key):
            rec({"type": "key", "key": _keyname(key), "pressed": True})

        def on_release(key):
            rec({"type": "key", "key": _keyname(key), "pressed": False})

        ml = mouse.Listener(on_move=on_move, on_click=on_click, on_scroll=on_scroll)
        kl = keyboard.Listener(on_press=on_press, on_release=on_release)
        _STATE["listeners"] = [ml, kl]
        ml.start()
        kl.start()
        return {"ok": True, "recording": True, "started": time.time()}


def stop(name: str = "") -> dict:
    with _LOCK:
        if not _STATE["recording"]:
            return {"ok": False, "error": "not_recording"}
        _STATE["recording"] = False
        for l in _STATE["listeners"]:
            try:
                l.stop()
            except Exception:
                pass
        events = list(_STATE["events"])
        dur = round(time.time() - _STATE["start"], 2)
        nm = str(name or _STATE["name"] or "").strip() or time.strftime("%Y%m%d_%H%M%S")
        nm = "".join(ch for ch in nm if ch not in '\\/:*?"<>|')[:80]
        REC_DIR.mkdir(parents=True, exist_ok=True)
        path = REC_DIR / (nm + ".json")
        rec = {"name": nm, "created": time.time(), "duration_s": dur,
               "events": events}
        path.write_text(json.dumps(rec, ensure_ascii=False, indent=1),
                        encoding="utf-8")
        _STATE["listeners"] = []
        return {"ok": True, "path": str(path), "events": len(events),
                "duration_s": dur}


def _load(name_or_path: str):
    p = Path(str(name_or_path or "")).expanduser()
    if not p.is_absolute():
        cand = REC_DIR / (str(name_or_path) + ("" if str(name_or_path).endswith(".json") else ".json"))
        if cand.is_file():
            p = cand
        else:
            p = Path(str(name_or_path))
    if not p.is_file():
        if str(name_or_path or "").strip():
            return None, str(p)
        rows = sorted(REC_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime,
                      reverse=True) if REC_DIR.is_dir() else []
        if not rows:
            return None, ""
        p = rows[0]
    try:
        return json.loads(p.read_text(encoding="utf-8")), str(p)
    except Exception:
        return None, str(p)


def list_recordings() -> dict:
    rows = []
    if REC_DIR.is_dir():
        for p in sorted(REC_DIR.glob("*.json"), key=lambda x: x.stat().st_mtime,
                        reverse=True)[:50]:
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                rows.append({"name": d.get("name") or p.stem,
                             "path": str(p), "events": len(d.get("events") or []),
                             "duration_s": d.get("duration_s"),
                             "mtime": p.stat().st_mtime})
            except Exception:
                pass
    return {"ok": True, "n": len(rows), "recordings": rows}


def replay(name_or_path: str = "", speed: float = 1.0,
           max_events: int = 5000) -> dict:
    rec, path = _load(name_or_path)
    if not rec:
        return {"ok": False, "error": "recording_not_found"}
    import pyautogui
    pg = pyautogui
    pg.FAILSAFE = True
    pg.PAUSE = 0.01
    evs = list(rec.get("events") or [])[:max(1, min(20000, int(max_events or 5000)))]
    sp = max(0.1, min(20.0, float(speed or 1.0)))
    start = time.time()
    last = 0.0
    for ev in evs:
        t = float(ev.get("t") or 0)
        delay = max(0.0, (t - last) / sp)
        if delay:
            time.sleep(min(delay, 5.0))
        last = t
        try:
            typ = ev.get("type")
            if typ == "move":
                pg.moveTo(int(ev.get("x", 0)), int(ev.get("y", 0)), duration=0)
            elif typ == "click":
                pg.moveTo(int(ev.get("x", 0)), int(ev.get("y", 0)), duration=0)
                btn = str(ev.get("button") or "left")
                if btn not in ("left", "right", "middle"):
                    btn = "left"
                if ev.get("pressed"):
                    pg.mouseDown(button=btn)
                else:
                    pg.mouseUp(button=btn)
            elif typ == "scroll":
                pg.scroll(int(ev.get("dy", 0)))
            elif typ == "key":
                k = str(ev.get("key") or "")
                if not k:
                    continue
                if ev.get("pressed"):
                    pg.keyDown(k)
                else:
                    pg.keyUp(k)
        except Exception:
            continue
    return {"ok": True, "path": path, "events": len(evs),
            "duration_s": round(time.time() - start, 2)}


__all__ = ["start", "stop", "replay", "list_recordings"]
