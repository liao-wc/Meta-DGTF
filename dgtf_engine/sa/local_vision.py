# -*- coding: utf-8 -*-
"""Local eyes/hands: screenshot, local OCR and a safe mouse-movement check.

No network is required for the local OCR path once rapidocr-onnxruntime is
installed. If it is unavailable, the module reports that honestly and falls
back to screen/geometry observation.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
try:
    from dgtf_engine.sa.runtime_deps import install_path as _install_path
    _install_path()
except Exception:
    pass
# optional isolated OCR target (keeps heavy OCR deps away from the base deps dir)
_OCR_DIR = Path(r"D:\DGTF_runtime_deps\ocr")
if _OCR_DIR.is_dir():
    import sys as _sys_ocr
    if str(_OCR_DIR) not in _sys_ocr.path:
        _sys_ocr.path.insert(0, str(_OCR_DIR))
DIR = ROOT / "dgtf_memory" / "self" / "practice"
STATE_PATH = ROOT / "dgtf_memory" / "self" / "eyes_hands.json"


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def available() -> dict:
    import importlib.util
    mods = {}
    for m in ("pyautogui", "PIL", "mss", "cv2", "rapidocr_onnxruntime",
              "pytesseract", "winocr", "uiautomation", "pynput"):
        try:
            mods[m] = bool(importlib.util.find_spec(m))
        except Exception:
            mods[m] = False
    return {"ok": True, "modules": mods,
            "eyes": bool(mods.get("pyautogui") and mods.get("PIL")),
            "local_ocr": bool(mods.get("rapidocr_onnxruntime")
                              or mods.get("pytesseract")
                              or mods.get("winocr")),
            "hands": bool(mods.get("pyautogui") and mods.get("uiautomation")),
            "at": _now()}


def screenshot(tag: str = "") -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    p = DIR / ("screen_" + (tag or time.strftime("%H%M%S")) + ".png")
    try:
        try:
            import mss
            with mss.mss() as sct:
                sct.shot(output=str(p))
        except Exception:
            import pyautogui
            pyautogui.screenshot(str(p))
        try:
            import importlib.util as _ilu
            _engine = "mss" if _ilu.find_spec("mss") else "pyautogui"
        except Exception:
            _engine = "pyautogui"
        return {"ok": p.is_file(), "path": str(p),
                "bytes": p.stat().st_size if p.is_file() else 0,
                "engine": _engine}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


def importlib_util_find_spec(name: str) -> bool:
    import importlib.util
    try:
        return bool(importlib.util.find_spec(name))
    except Exception:  # noqa: BLE001
        return False


def _winocr_result(path: str) -> dict:
    """Windows native OCR (winocr + Pillow): no model download, CPU only."""
    from PIL import Image
    import winocr
    img = Image.open(str(path)).convert("RGB")
    result = winocr.recognize_pil_sync(img, "zh-Hans")
    text = str((result or {}).get("text") or "")
    lines = (result or {}).get("lines") or []
    return {"ok": bool(text.strip()), "engine": "winocr", "text": text,
            "lines": lines, "items": len(lines), "path": str(path)}


def ocr_boxes(path: str) -> dict:
    p = Path(str(path or ""))
    if not p.is_file():
        return {"ok": False, "error": "file_not_found"}
    try:
        from rapidocr_onnxruntime import RapidOCR
        engine = RapidOCR()
        result, _elapsed = engine(str(p))
        rows = []
        for item in result or []:
            try:
                box, text, score = item[0], item[1], item[2]
                xs = [float(pt[0]) for pt in box]
                ys = [float(pt[1]) for pt in box]
                rows.append({"text": str(text), "score": round(float(score), 3),
                             "box": [[int(x), int(y)] for x, y in box],
                             "center": [int(sum(xs) / len(xs)), int(sum(ys) / len(ys))]})
            except Exception:
                continue
        return {"ok": True, "engine": "rapidocr", "items": rows,
                "text": chr(10).join(r["text"] for r in rows), "path": str(p)}
    except Exception as exc:  # noqa: BLE001
        if importlib_util_find_spec("winocr"):
            try:
                w = _winocr_result(str(p))
                rows = []
                for line in w.get("lines") or []:
                    for word in line.get("words") or []:
                        br = word.get("bounding_rect") or {}
                        x = float(br.get("x") or 0)
                        y = float(br.get("y") or 0)
                        ww = float(br.get("width") or 0)
                        hh = float(br.get("height") or 0)
                        rows.append({"text": str(word.get("text") or ""),
                                     "score": 0.0,
                                     "box": [[int(x), int(y)],
                                             [int(x + ww), int(y)],
                                             [int(x + ww), int(y + hh)],
                                             [int(x), int(y + hh)]],
                                     "center": [int(x + ww / 2), int(y + hh / 2)]})
                return {"ok": True, "engine": "winocr", "items": rows,
                        "text": w.get("text") or "", "path": str(p)}
            except Exception as exc2:  # noqa: BLE001
                return {"ok": False, "engine": "winocr",
                        "rapidocr_error": "%s: %s" % (type(exc).__name__, str(exc)[:150]),
                        "error": "%s: %s" % (type(exc2).__name__, str(exc2)[:300])}
        return {"ok": False, "engine": "rapidocr",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


def ocr_local(path: str) -> dict:
    p = Path(str(path or ""))
    if not p.is_file():
        return {"ok": False, "error": "file_not_found"}
    try:
        from rapidocr_onnxruntime import RapidOCR
        engine = RapidOCR()
        result, _elapsed = engine(str(p))
        texts = []
        for row in result or []:
            try:
                if len(row) >= 2:
                    texts.append(str(row[1]))
            except Exception:
                pass
        text = chr(10).join(texts)
        return {"ok": True, "engine": "rapidocr", "text": text,
                "items": len(texts), "path": str(p)}
    except Exception as exc:  # noqa: BLE001
        if importlib_util_find_spec("winocr"):
            try:
                w = _winocr_result(str(p))
                return {"ok": bool(w.get("ok")), "engine": "winocr",
                        "text": w.get("text") or "", "items": w.get("items") or 0,
                        "path": str(p),
                        "rapidocr_error": "%s: %s" % (type(exc).__name__, str(exc)[:150])}
            except Exception as exc2:  # noqa: BLE001
                return {"ok": False, "engine": "winocr",
                        "rapidocr_error": "%s: %s" % (type(exc).__name__, str(exc)[:150]),
                        "error": "%s: %s" % (type(exc2).__name__, str(exc2)[:300])}
        return {"ok": False, "engine": "rapidocr",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}



def locate_text(path: str, needle: str) -> dict:
    """Locate visible text in a screenshot; returns center/box for grounding."""
    want = str(needle or "").strip().lower()
    if not want:
        return {"ok": False, "error": "needle_required"}
    r = ocr_boxes(str(path))
    if not r.get("ok"):
        return {"ok": False, "error": r.get("error") or "ocr_failed",
                "engine": r.get("engine")}
    best = None
    for item in r.get("items") or []:
        text = str(item.get("text") or "")
        low = text.lower()
        if want in low or low in want:
            score = len(want) / max(1, len(low))
            if best is None or score > best[0]:
                best = (score, item)
    if not best:
        return {"ok": True, "found": False, "engine": r.get("engine"),
                "text": "", "items": len(r.get("items") or [])}
    item = best[1]
    return {"ok": True, "found": True, "engine": r.get("engine"),
            "text": item.get("text"), "center": item.get("center"),
            "box": item.get("box"), "items": len(r.get("items") or [])}


def hands() -> dict:
    try:
        import pyautogui
        w, h = pyautogui.size()
        px, py = pyautogui.position()
        tx, ty = int(w // 2), int(h // 2)
        pyautogui.moveTo(tx, ty, duration=0.15)
        time.sleep(0.05)
        nx, ny = pyautogui.position()
        pyautogui.moveTo(px, py, duration=0.15)
        moved = abs(nx - px) > 10 or abs(ny - py) > 10
        return {"ok": bool(moved and w > 0 and h > 0),
                "screen": [int(w), int(h)],
                "before": [int(px), int(py)],
                "moved": [int(nx), int(ny)]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


def window_typing() -> dict:
    """Open a fresh Notepad, type a test phrase, verify it via clipboard,
    then kill the test process without saving. Reversible and isolated."""
    import subprocess
    proc = None
    old_clip = ""
    try:
        try:
            import pyperclip
            old_clip = pyperclip.paste()
        except Exception:
            pyperclip = None
        _script = ("import tkinter as tk;"
                   "r=tk.Tk();r.title('SA Hands Test');r.geometry('420x120');"
                   "e=tk.Entry(r);e.pack();e.focus_set();r.mainloop()")
        proc = subprocess.Popen([sys.executable, "-c", _script],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        time.sleep(1.2)
        import pygetwindow as gw
        wins = [w for w in gw.getAllWindows()
                if "SA Hands Test" in str(w.title)]
        if not wins:
            return {"ok": False, "error": "test_window_not_found"}
        win = wins[0]
        win.activate()
        time.sleep(0.3)
        import pyautogui
        phrase = "SA HANDS 2026"
        pyautogui.write(phrase, interval=0.02)
        time.sleep(0.2)
        pyautogui.hotkey("ctrl", "a")
        pyautogui.hotkey("ctrl", "c")
        time.sleep(0.2)
        text = ""
        if pyperclip is not None:
            text = str(pyperclip.paste())
        _norm = lambda s: str(s or "").replace(" ", "").upper()
        ok = _norm(phrase) in _norm(text)
        out = {"ok": bool(ok), "window": str(win.title), "typed": phrase,
               "readback": text[:120]}
        return out
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:250])}
    finally:
        try:
            if proc is not None and proc.poll() is None:
                subprocess.run(["taskkill", "/PID", str(proc.pid), "/F"],
                               capture_output=True, timeout=10)
        except Exception:
            pass
        try:
            if pyperclip is not None:
                pyperclip.copy(old_clip)
        except Exception:
            pass


def eye_test_image() -> Path:
    DIR.mkdir(parents=True, exist_ok=True)
    from PIL import Image, ImageDraw, ImageFont
    p = DIR / "eye_test.png"
    img = Image.new("RGB", (640, 180), "black")
    d = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("arial.ttf", 46)
    except Exception:
        font = ImageFont.load_default()
    d.text((30, 55), "SA EYES 2026", fill="white", font=font)
    img.save(p)
    return p


def practice() -> dict:
    DIR.mkdir(parents=True, exist_ok=True)
    shot = screenshot("eye")
    eyes = {"ok": bool(shot.get("ok")), "screenshot": shot}
    img = eye_test_image()
    ocr = ocr_local(str(img))
    eyes["ocr_test"] = {k: ocr.get(k) for k in ("ok", "engine", "text", "error")}
    eyes["ocr_reads_sa"] = bool(ocr.get("ok") and
                                ("SA" in str(ocr.get("text")).upper()
                                 or "EYES" in str(ocr.get("text")).upper()))
    h = hands()
    # real window typing is rate-limited (once/hour) to avoid disturbing the user
    last = 0.0
    try:
        last = float((status() or {}).get("typing_at") or 0)
    except Exception:
        pass
    typing = None
    if time.time() - last > 3600:
        typing = window_typing()
    out = {"schema": "meta_dgtf.eyes_hands.v1", "at": _now(),
           "available": available(), "eyes": eyes, "hands": h,
           "window_typing": typing, "typing_at": time.time() if typing else last,
           "ok": bool(eyes.get("ok") and h.get("ok")),
           "local_ocr_ok": bool(ocr.get("ok")),
           "ocr_text": str(ocr.get("text") or "")[:500]}
    STATE_PATH.parent.mkdir(parents=True, exist_ok=True)
    STATE_PATH.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def status() -> dict:
    try:
        d = json.loads(STATE_PATH.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else available()
    except Exception:
        return available()


__all__ = ["available", "screenshot", "ocr_local", "ocr_boxes", "locate_text", "hands", "window_typing",
           "practice", "status"]
