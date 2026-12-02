# -*- coding: utf-8 -*-
"""OCR-driven desktop computer use (active window, dry-run by default)."""
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ALLOW = ROOT / "dgtf_memory" / "autonomy" / "desktop_allow.json"


def _click_allowed():
    try:
        d = json.loads(ALLOW.read_text(encoding="utf-8"))
        return bool(d.get("click_enabled"))
    except Exception:
        return False


def _capture():
    import pygetwindow as gw
    from PIL import ImageGrab
    win = gw.getActiveWindow()
    if win is None:
        return None, None, None
    bbox = (int(win.left), int(win.top),
            int(win.left + win.width), int(win.top + win.height))
    img = ImageGrab.grab(bbox=bbox)
    return img, win, bbox


def _ocr(img):
    import winocr
    r = winocr.recognize_pil_sync(img, "zh-Hans-CN")
    words = []
    lines = []
    for ln in (r.get("lines") or []):
        lw = []
        for w in (ln.get("words") or []):
            wd = {"text": str(w.get("text") or ""),
                  "rect": w.get("bounding_rect") or {}}
            words.append(wd); lw.append(wd)
        if lw:
            rects = [x["rect"] for x in lw]
            x0 = min(float(x.get("x") or 0) for x in rects)
            y0 = min(float(x.get("y") or 0) for x in rects)
            x1 = max(float(x.get("x") or 0) + float(x.get("width") or 0)
                     for x in rects)
            y1 = max(float(x.get("y") or 0) + float(x.get("height") or 0)
                     for x in rects)
            lines.append({"text": "".join(x["text"] for x in lw),
                          "rect": {"x": x0, "y": y0,
                                   "width": x1 - x0, "height": y1 - y0}})
    return str(r.get("text") or ""), words, lines


def desktop_ocr(max_chars=3000):
    img, win, bbox = _capture()
    if img is None:
        return {"ok": False, "error": "no_active_window"}
    try:
        text, words, lines = _ocr(img)
        return {"ok": bool(text.strip()), "title": str(win.title or ""),
                "text": text[:max_chars], "words": [w["text"] for w in words][:60],
                "lines": [l["text"] for l in lines][:30],
                "engine": "desktop_imagegrab_winocr"}
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                  str(exc)[:160])}


def desktop_click_text(text, dry_run=True):
    target = str(text or "").strip()
    if not target:
        return {"ok": False, "error": "text_required"}
    img, win, bbox = _capture()
    if img is None:
        return {"ok": False, "error": "no_active_window"}
    try:
        _, words, lines = _ocr(img)
        hit = None
        for w in words:
            if target.lower() in str(w["text"]).lower():
                hit = w
                break
        if hit is None:
            for ln in lines:
                if target.replace(" ", "").lower() in \
                        str(ln["text"]).replace(" ", "").lower():
                    hit = {"text": ln["text"], "rect": ln["rect"]}
                    break
        if hit is None:
            return {"ok": False, "error": "text_not_found", "target": target,
                    "words": [w["text"] for w in words][:40]}
        rect = hit["rect"]
        scale_x = max(1.0, img.width / max(1.0, win.width))
        scale_y = max(1.0, img.height / max(1.0, win.height))
        cx = bbox[0] + (float(rect.get("x") or 0) +
                        float(rect.get("width") or 0) / 2) * scale_x
        cy = bbox[1] + (float(rect.get("y") or 0) +
                        float(rect.get("height") or 0) / 2) * scale_y
        out = {"ok": True, "title": str(win.title or ""),
               "clicked_text": hit["text"],
               "coords": [round(cx, 1), round(cy, 1)],
               "dry_run": bool(dry_run)}
        if dry_run:
            return out
        if not _click_allowed():
            out.update({"ok": False, "error": "desktop_click_disabled",
                        "hint": "set dgtf_memory/autonomy/desktop_allow.json "
                                "click_enabled=true"})
            return out
        import pyautogui
        pyautogui.click(cx, cy)
        out["clicked"] = True
        return out
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                  str(exc)[:160])}
