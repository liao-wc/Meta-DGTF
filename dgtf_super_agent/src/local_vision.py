# -*- coding: utf-8 -*-
"""Local eyes/hands: screenshot, local OCR and a safe mouse-movement check.

No network is required for the local OCR path once rapidocr-onnxruntime is
installed. If it is unavailable, the module reports that honestly and falls
back to screen/geometry observation.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
try:
    from .runtime_deps import install_path as _install_path
    _install_path()
except Exception:
    pass
DIR = ROOT / "dgtf_memory" / "self" / "practice"
STATE_PATH = ROOT / "dgtf_memory" / "self" / "eyes_hands.json"


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def available() -> dict:
    import importlib.util
    mods = {}
    for m in ("pyautogui", "PIL", "mss", "cv2", "rapidocr_onnxruntime",
              "pytesseract", "uiautomation", "pynput"):
        try:
            mods[m] = bool(importlib.util.find_spec(m))
        except Exception:
            mods[m] = False
    return {"ok": True, "modules": mods,
            "eyes": bool(mods.get("pyautogui") and mods.get("PIL")),
            "local_ocr": bool(mods.get("rapidocr_onnxruntime") or mods.get("pytesseract")),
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
        return {"ok": p.is_file(), "path": str(p),
                "bytes": p.stat().st_size if p.is_file() else 0,
                "engine": "mss" if __import__("importlib").util.find_spec("mss") else "pyautogui"}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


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
                # RapidOCR row: [box, text, score]
                if len(row) >= 2:
                    texts.append(str(row[1]))
            except Exception:
                pass
        text = chr(10).join(texts)
        return {"ok": True, "engine": "rapidocr", "text": text,
                "items": len(texts), "path": str(p)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "engine": "rapidocr",
                "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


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
        return {"ok": abs(nx - tx) <= 3 and abs(ny - ty) <= 3,
                "screen": [int(w), int(h)],
                "before": [int(px), int(py)],
                "moved": [int(nx), int(ny)]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}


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
    out = {"schema": "meta_dgtf.eyes_hands.v1", "at": _now(),
           "available": available(), "eyes": eyes, "hands": h,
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


__all__ = ["available", "screenshot", "ocr_local", "hands", "practice", "status"]
