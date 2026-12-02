# -*- coding: utf-8 -*-
"""Vision provider abstraction: VLM (OpenAI-compatible) with OCR fallback."""
import base64
import json
import os
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG = ROOT / "dgtf_memory" / "vision_config.json"


def provider_status():
    base = os.environ.get("DG_VLM_BASE_URL", "")
    key = os.environ.get("DG_VLM_API_KEY", "")
    model = os.environ.get("DG_VLM_MODEL", "")
    if not (base and key and model):
        try:
            d = json.loads(CONFIG.read_text(encoding="utf-8"))
            base = base or str(d.get("base_url") or "")
            key = key or str(d.get("api_key") or "")
            model = model or str(d.get("model") or "")
        except Exception:
            pass
    return {"configured": bool(base and key and model),
            "base_url": base, "model": model,
            "has_key": bool(key)}


def _post_vision(path, prompt):
    st = provider_status()
    if not st["configured"]:
        return {"ok": False, "error": "no_vision_provider",
                "provider": {k: st[k] for k in ("configured", "model",
                                                "has_key")}}
    key = os.environ.get("DG_VLM_API_KEY") or ""
    if not key:
        try:
            key = str(json.loads(CONFIG.read_text(encoding="utf-8")).get(
                "api_key") or "")
        except Exception:
            key = ""
    b64 = base64.b64encode(Path(path).read_bytes()).decode()
    body = json.dumps({
        "model": st["model"],
        "messages": [{"role": "user", "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {
                "url": "data:image/png;base64," + b64}}]}],
        "temperature": 0, "max_tokens": 300}).encode()
    req = urllib.request.Request(
        st["base_url"].rstrip("/") + "/chat/completions", data=body,
        headers={"Content-Type": "application/json",
                 "Authorization": "Bearer " + key})
    try:
        op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        d = json.loads(op.open(req, timeout=60).read().decode(
            "utf-8", "replace"))
        txt = str(((d.get("choices") or [{}])[0].get("message") or {})
                  .get("content") or "")
        return {"ok": True, "text": txt, "provider": "vlm"}
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                  str(exc)[:200])}


def ocr_image(path):
    try:
        from PIL import Image
        import winocr
        img = Image.open(path)
        r = winocr.recognize_pil_sync(img, "zh-Hans-CN")
        lines = []
        for ln in (r.get("lines") or []):
            lw = []
            for w in (ln.get("words") or []):
                lw.append({"text": str(w.get("text") or ""),
                           "rect": w.get("bounding_rect") or {}})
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
                                       "width": x1 - x0,
                                       "height": y1 - y0}})
        return {"ok": True, "text": str(r.get("text") or ""),
                "lines": lines, "engine": "winocr"}
    except Exception as exc:
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__,
                                                  str(exc)[:200])}


def describe_image(path, prompt="Describe this image."):
    r = _post_vision(path, prompt)
    if r.get("ok"):
        return r
    o = ocr_image(path)
    return {"ok": False, "error": r.get("error"), "provider": r.get("provider"),
            "ocr_fallback": o}


def ground_image(path, target):
    st = provider_status()
    if st["configured"]:
        r = _post_vision(
            path, "Locate the UI element containing text '%s'. Reply only "
                  "JSON {\"bbox\":[x,y,w,h]} in image pixels." % target)
        if r.get("ok"):
            return {"ok": True, "provider": "vlm", "raw": r.get("text")}
    o = ocr_image(path)
    if not o.get("ok"):
        return {"ok": False, "error": o.get("error"),
                "provider": "ocr_fallback"}
    low = str(target or "").replace(" ", "").lower()
    for ln in o.get("lines") or []:
        if low in str(ln["text"]).replace(" ", "").lower():
            return {"ok": True, "provider": "ocr_fallback",
                    "text": ln["text"], "bbox": ln["rect"]}
    return {"ok": False, "error": "target_not_found",
            "provider": "ocr_fallback", "lines": [l["text"] for l in
                                                  (o.get("lines") or [])][:30]}
