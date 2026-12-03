# -*- coding: utf-8 -*-
"""Vision provider abstraction: VLM (OpenAI-compatible) with OCR fallback."""
import base64
import json
import os
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
CONFIG = ROOT / "dgtf_memory" / "vision_config.json"
LLAMA_EXE = ROOT / "tools" / "llama-b12811" / "llama-mtmd-cli.exe"
LLAMA_DIR = ROOT / "local_model" / "models" / "Qwen2.5-VL-3B-Instruct-GGUF"
LLAMA_MODEL = LLAMA_DIR / "Qwen2.5-VL-3B-Instruct-Q4_K_M.gguf"
LLAMA_MMPROJ = LLAMA_DIR / "mmproj-Qwen2.5-VL-3B-Instruct-Q8_0.gguf"
CUDA_RUNTIME = ROOT / "tools" / "ollama" / "lib" / "ollama" / "cuda_v12"


def _load_sa_env():
    if os.environ.get("_DGTF_ENV_LOADED") == "1":
        return
    try:
        for ln in (ROOT / ".env").read_text(
                encoding="utf-8", errors="replace").splitlines():
            ln = ln.strip()
            if not ln or ln.startswith("#") or "=" not in ln:
                continue
            k, v = ln.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and v and k not in os.environ:
                os.environ[k] = v
    except Exception:
        pass
    os.environ["_DGTF_ENV_LOADED"] = "1"




def _parse_bbox(raw):
    import re
    try:
        m = re.search(r"\{.*\}", str(raw), re.S)
        if not m:
            return None
        d = json.loads(m.group(0))
        box = d.get("bbox_2d") or d.get("bbox") or d.get("box")
        if not (isinstance(box, list) and len(box) == 4):
            return None
        a, b, c, e = [float(x) for x in box]
        if d.get("bbox_2d"):
            x, y = min(a, c), min(b, e)
            w, h = abs(c - a), abs(e - b)
        else:
            x, y, w, h = a, b, c, e
        if w <= 0 or h <= 0:
            return None
        return {"bbox": {"x": x, "y": y, "width": w, "height": h},
                "center": [round(x + w / 2, 1), round(y + h / 2, 1)],
                "label": d.get("label") or ""}
    except Exception:
        return None


def provider_status():
    _load_sa_env()
    base = os.environ.get("DG_VLM_BASE_URL", "")
    key = os.environ.get("DG_VLM_API_KEY", "")
    model = os.environ.get("DG_VLM_MODEL", "")
    provider = "none"
    if not (base and key and model):
        try:
            d = json.loads(CONFIG.read_text(encoding="utf-8"))
            base = base or str(d.get("base_url") or "")
            key = key or str(d.get("api_key") or "")
            model = model or str(d.get("model") or "")
            if base and key and model:
                provider = "config"
        except Exception:
            pass
    if not (base and key and model) and LLAMA_EXE.is_file() and \
            LLAMA_MODEL.is_file() and LLAMA_MMPROJ.is_file():
        return {"configured": True, "provider": "llama_mtmd",
                "base_url": "", "model": LLAMA_MODEL.name,
                "has_key": True}
    if not (base and key and model):
        dk = os.environ.get("DEEPSEEK_API_KEY") or ""
        if dk:
            base = (os.environ.get("DEEPSEEK_BASE_URL") or
                    os.environ.get("DGTF_BASE_URL") or
                    "https://api.deepseek.com")
            key = dk
            model = os.environ.get("DEEPSEEK_MODEL") or "deepseek-flash"
            provider = "deepseek_text"
    if not (base and key and model):
        qk = os.environ.get("QWEN_API_KEY") or os.environ.get(
            "Qwen_API_key") or os.environ.get("DASHSCOPE_API_KEY") or ""
        if qk:
            base = os.environ.get("QWEN_BASE_URL") or \
                "https://dashscope.aliyuncs.com/compatible-mode/v1"
            key = qk
            model = os.environ.get("QWEN_VL_MODEL") or \
                "qwen2.5-vl-72b-instruct"
            provider = "qwen"
    if not (base and key and model):
        ok = os.environ.get("OPENAI_API_KEY") or ""
        if ok:
            base = os.environ.get("OPENAI_BASE_URL") or \
                "https://api.openai.com/v1"
            key = ok
            model = os.environ.get("OPENAI_VLM_MODEL") or "gpt-4o-mini"
            provider = "openai"
    return {"configured": bool(base and key and model),
            "provider": provider, "base_url": base, "model": model,
            "has_key": bool(key)}


def _post_vision(path, prompt, min_tokens=0):
    st = provider_status()
    if not st["configured"]:
        return {"ok": False, "error": "no_vision_provider",
                "provider": {k: st[k] for k in ("configured", "model",
                                                "has_key")}}
    _load_sa_env()
    key = os.environ.get("DG_VLM_API_KEY") or ""
    if not key:
        try:
            key = str(json.loads(CONFIG.read_text(encoding="utf-8")).get(
                "api_key") or "")
        except Exception:
            key = ""
    if not key and st.get("provider") == "deepseek_text":
        key = os.environ.get("DEEPSEEK_API_KEY") or ""
    if not key and st.get("provider") == "qwen":
        key = (os.environ.get("QWEN_API_KEY") or
               os.environ.get("Qwen_API_key") or
               os.environ.get("DASHSCOPE_API_KEY") or "")
    if not key and st.get("provider") == "openai":
        key = os.environ.get("OPENAI_API_KEY") or ""
    if st.get("provider") == "llama_mtmd":
        cmd = [str(LLAMA_EXE), "-m", str(LLAMA_MODEL),
               "--mmproj", str(LLAMA_MMPROJ),
               "--image", str(path), "-p", str(prompt or "描述图片"),
               "-n", "256", "--temp", "0", "-ngl", "99"]
        if min_tokens:
            cmd += ["--image-min-tokens", str(int(min_tokens))]
        env = dict(os.environ)
        if CUDA_RUNTIME.is_dir():
            env["PATH"] = str(CUDA_RUNTIME) + ";" + env.get("PATH", "")
        try:
            r = subprocess.run(cmd, capture_output=True, text=True,
                               encoding="utf-8", errors="replace",
                               env=env, timeout=240)
            txt = str(r.stdout or "").strip()
            if r.returncode == 0 and txt:
                return {"ok": True, "text": txt,
                        "provider": "llama_mtmd"}
            return {"ok": False, "error": "llama_mtmd_failed rc=%s" %
                    r.returncode, "stdout": txt[-500:],
                    "provider": "llama_mtmd"}
        except Exception as exc:
            return {"ok": False, "error": "%s: %s" % (
                type(exc).__name__, str(exc)[:200]),
                "provider": "llama_mtmd"}
    if st.get("provider") == "deepseek_text":
        o = ocr_image(path)
        ocr_text = str(o.get("text") or "")
        prompt = (str(prompt or "描述图片") +
                  "\n\n[图片 OCR 文本]\n" + ocr_text[:2500] +
                  "\n\n只根据 OCR 文本回答；如果 OCR 不足请说明。")
        body = json.dumps({
            "model": st["model"],
            "messages": [{"role": "user", "content": prompt}],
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
            return {"ok": True, "text": txt,
                    "provider": "deepseek_text",
                    "mode": "ocr_text_reasoning",
                    "ocr_text": ocr_text[:1000]}
        except Exception as exc:
            try:
                detail = exc.read().decode("utf-8", "replace")[:200]
            except Exception:
                detail = ""
            return {"ok": False, "error": "%s: %s %s" % (
                type(exc).__name__, str(exc)[:120], detail),
                "provider": "deepseek_text",
                "ocr_text": ocr_text[:1000]}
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




_COLOR_RULES = {
    "red": lambda r, g, b: (r > 170) & (g < 110) & (b < 110),
    "blue": lambda r, g, b: (b > 140) & (r < 130) & (g < 170),
    "green": lambda r, g, b: (g > 130) & (r < 140) & (b < 140),
    "yellow": lambda r, g, b: (r > 170) & (g > 170) & (b < 120),
    "purple": lambda r, g, b: (r > 100) & (b > 100) & (g < 110),
}


def _find_color_shape(path, target):
    try:
        import numpy as np
        from PIL import Image
        t = str(target or "").lower()
        colors = [c for c in _COLOR_RULES if c in t]
        if not colors:
            return None
        img = Image.open(path).convert("RGB")
        arr = np.asarray(img)
        r, g, b = arr[:, :, 0], arr[:, :, 1], arr[:, :, 2]
        mask = np.zeros(arr.shape[:2], dtype=bool)
        for c in colors:
            mask |= _COLOR_RULES[c](r, g, b)
        area = int(mask.sum())
        if area < 50:
            return None
        ys, xs = np.where(mask)
        x0, x1 = int(xs.min()), int(xs.max())
        y0, y1 = int(ys.min()), int(ys.max())
        w, h = max(1, x1 - x0 + 1), max(1, y1 - y0 + 1)
        fill = round(area / float(w * h), 3)
        aspect = round(w / float(h), 2)
        shape = ""
        if "circle" in t or "圆" in t:
            shape = "circle"
            ok = 0.55 <= fill <= 0.95 and 0.8 <= aspect <= 1.25
        elif "triangle" in t or "三角" in t:
            shape = "triangle"
            ok = 0.3 <= fill <= 0.65
        elif "square" in t or "方" in t or "rectangle" in t:
            shape = "square" if ("square" in t or "方" in t) else "rectangle"
            ok = fill >= 0.75 and (0.7 <= aspect <= 1.4
                                   if shape == "square" else True)
        else:
            ok = fill >= 0.5
        if not ok:
            return None
        return {"ok": True, "provider": "color_shape", "color": colors[0],
                "shape": shape, "fill": fill, "aspect": aspect,
                "bbox": {"x": float(x0), "y": float(y0),
                         "width": float(w), "height": float(h)},
                "center": [round(x0 + w / 2, 1), round(y0 + h / 2, 1)]}
    except Exception:
        return None


def _ocr_match(o, target, scale=1.0):
    low = str(target or "").replace(" ", "").lower()
    import difflib as _difflib
    for ln in o.get("lines") or []:
        cand = str(ln["text"]).replace(" ", "").lower()
        exact = bool(low and low in cand)
        fuzzy = bool(low and len(low) >= 4 and
                     _difflib.SequenceMatcher(None, low, cand).ratio() >= 0.8)
        if exact or fuzzy:
            r = dict(ln["rect"])
            if scale != 1.0:
                for k in ("x", "y", "width", "height"):
                    r[k] = round(float(r.get(k, 0)) / scale, 2)
            return {"ok": True, "provider": "ocr_anchor",
                    "text": ln["text"], "bbox": r,
                    "center": [round(float(r.get("x", 0)) +
                                     float(r.get("width", 0)) / 2, 1),
                               round(float(r.get("y", 0)) +
                                     float(r.get("height", 0)) / 2, 1)],
                    "latency": "fast"}
    return None


def _ocr_ground(path, target):
    o = ocr_image(path)
    if o.get("ok"):
        hit = _ocr_match(o, target)
        if hit:
            return hit
    # retry at 2x scale: small/noisy text is often missed at native size
    tmp = None
    try:
        import tempfile
        from PIL import Image
        im = Image.open(path).convert("RGB")
        big = im.resize((im.width * 2, im.height * 2), Image.LANCZOS)
        tmp = Path(tempfile.gettempdir()) / "dgtf_ocr_2x.png"
        big.save(tmp, "PNG")
        o2 = ocr_image(str(tmp))
        if o2.get("ok"):
            hit = _ocr_match(o2, target, scale=2.0)
            if hit:
                hit["retry"] = "ocr_2x"
                return hit
    except Exception:
        pass
    finally:
        if tmp is not None:
            try:
                tmp.unlink()
            except Exception:
                pass
    return None


def _verify_ground_crop(path, target, bbox):
    """Crop a grounding bbox and ask the local VLM whether the target is in it."""
    try:
        import tempfile
        from PIL import Image
        im = Image.open(str(path)).convert("RGB")
        x = int(bbox.get("x", 0))
        y = int(bbox.get("y", 0))
        w = max(1, int(bbox.get("width", 1)))
        h = max(1, int(bbox.get("height", 1)))
        x2 = min(im.width, x + w)
        y2 = min(im.height, y + h)
        if x >= im.width or y >= im.height or x2 <= x or y2 <= y:
            return False
        crop = im.crop((max(0, x), max(0, y), x2, y2))
        tmp = Path(tempfile.gettempdir()) / "dgtf_ground_verify.png"
        crop.save(tmp, "PNG")
        try:
            r = describe_image(
                str(tmp), "Does this cropped image show or contain: %s ? "
                          "Answer yes or no." % str(target or ""))
        finally:
            try:
                tmp.unlink()
            except Exception:
                pass
        text = str(r.get("text") or "").strip().lower()
        return bool(text.startswith("yes") or " yes" in text[:20])
    except Exception:
        return False


def _verify_or_repair_crop(path, target, bbox):
    """Verify a bbox crop; on failure expand it and verify once more."""
    if _verify_ground_crop(path, target, bbox):
        return {"ok": True, "verified": True, "repaired": False,
                "bbox": dict(bbox)}
    try:
        from PIL import Image
        im = Image.open(str(path)).convert("RGB")
        x = int(bbox.get("x", 0))
        y = int(bbox.get("y", 0))
        w = max(1, int(bbox.get("width", 1)))
        h = max(1, int(bbox.get("height", 1)))
        pad = max(20, int(max(w, h) * 0.4))
        nb = {"x": max(0, x - pad), "y": max(0, y - pad),
              "width": min(im.width, x + w + pad) - max(0, x - pad),
              "height": min(im.height, y + h + pad) - max(0, y - pad)}
        if nb["width"] <= 0 or nb["height"] <= 0:
            return {"ok": False, "verified": False, "repaired": False,
                    "bbox": dict(bbox)}
        if _verify_ground_crop(path, target, nb):
            return {"ok": True, "verified": True, "repaired": True,
                    "bbox": nb}
    except Exception:
        pass
    return {"ok": False, "verified": False, "repaired": False,
            "bbox": dict(bbox)}


def ground_image(path, target, prefer_ocr=True, refine=False):
    if prefer_ocr:
        fast = _ocr_ground(path, target)
        if fast:
            return fast
        fast = _find_color_shape(path, target)
        if fast:
            return fast
    st = provider_status()
    _gp = ("Locate the element labeled '%s'. Output only JSON: "
           "{\"bbox_2d\":[x1,y1,x2,y2],\"label\":\"%s\"} in image "
           "pixels." % (target, target))
    if refine and st.get("provider") == "llama_mtmd":
        coarse = _parse_bbox(str(_post_vision(path, _gp,
                                              min_tokens=1024).get("text")
                                 or ""))
        if coarse:
            try:
                import tempfile
                from PIL import Image
                im = Image.open(path).convert("RGB")
                b = coarse["bbox"]
                mx = max(20.0, b["width"] * 0.35)
                my = max(20.0, b["height"] * 0.35)
                box = (max(0, int(b["x"] - mx)), max(0, int(b["y"] - my)),
                       min(im.width, int(b["x"] + b["width"] + mx)),
                       min(im.height, int(b["y"] + b["height"] + my)))
                crop = im.crop(box)
                tmp = Path(tempfile.gettempdir()) / "dgtf_ground_crop.png"
                crop.save(tmp)
                fine = _parse_bbox(str(_post_vision(
                    str(tmp), _gp, min_tokens=1024).get("text") or ""))
                try:
                    tmp.unlink()
                except Exception:
                    pass
                if fine:
                    fb = fine["bbox"]
                    return {"ok": True, "provider": "llama_mtmd_refined",
                            "bbox": {"x": fb["x"] + box[0],
                                     "y": fb["y"] + box[1],
                                     "width": fb["width"],
                                     "height": fb["height"]},
                            "center": [round(fb["x"] + box[0] +
                                             fb["width"] / 2, 1),
                                       round(fb["y"] + box[1] +
                                             fb["height"] / 2, 1)],
                            "coarse_bbox": b, "crop": list(box)}
            except Exception:
                pass
    if st["configured"] and st.get("provider") in (
            "qwen", "openai", "config", "llama_mtmd"):
        r = _post_vision(
            path, _gp, min_tokens=1024)
        if r.get("ok"):
            parsed = _parse_bbox(r.get("text"))
            out = {"ok": True, "provider": "vlm", "raw": r.get("text")}
            if parsed:
                try:
                    _vr = _verify_or_repair_crop(
                        path, target, parsed["bbox"])
                    parsed["verified"] = _vr.get("verified")
                    parsed["repaired"] = _vr.get("repaired")
                    if _vr.get("ok") and _vr.get("repaired"):
                        parsed["bbox"] = _vr["bbox"]
                        _b = _vr["bbox"]
                        parsed["center"] = [
                            round(float(_b.get("x", 0)) +
                                  float(_b.get("width", 0)) / 2, 1),
                            round(float(_b.get("y", 0)) +
                                  float(_b.get("height", 0)) / 2, 1)]
                except Exception:
                    parsed["verified"] = None
                if parsed.get("verified") is False:
                    o = ocr_image(path)
                    hit = _ocr_match(o, target) if o.get("ok") else None
                    if hit:
                        hit["retry"] = "vlm_verify_failed_ocr"
                        return hit
                out.update(parsed)
            return out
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


def verify_bbox(image_path, bbox, target):
    """Crop a bbox and ask the local VLM whether it shows the target."""
    import re as _re
    from PIL import Image
    try:
        if isinstance(bbox, str):
            parts = [float(v) for v in _re.split(r"[,，\s]+", bbox.strip())
                     if v][:4]
        else:
            parts = [float(v) for v in list(bbox)[:4]]
        x, y, w, h = parts
    except Exception:
        return {"ok": False, "error": "bad_bbox"}
    if w <= 0 or h <= 0:
        return {"ok": False, "error": "bad_bbox"}
    try:
        im = Image.open(str(image_path)).convert("RGB")
    except Exception as exc:
        return {"ok": False, "error": "image_open_failed",
                "detail": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
    x2 = min(im.width, int(x + w))
    y2 = min(im.height, int(y + h))
    if x >= im.width or y >= im.height or x2 <= x or y2 <= y:
        return {"ok": False, "error": "bbox_out_of_bounds",
                "image_size": [im.width, im.height], "bbox": [x, y, w, h]}
    crop = im.crop((int(x), int(y), x2, y2))
    try:
        import time as _time
        outdir = (Path(__file__).resolve().parents[2] / "dgtf_memory" /
                  "evals" / "work" / "bbox_verify")
        outdir.mkdir(parents=True, exist_ok=True)
        fp = outdir / ("bbox_%s_%s.png" % (_time.strftime("%Y%m%d_%H%M%S"),
                                           abs(hash((str(image_path), x, y, w, h))) % 100000))
        crop.save(fp, "PNG")
    except Exception as exc:
        return {"ok": False, "error": "crop_save_failed",
                "detail": "%s: %s" % (type(exc).__name__, str(exc)[:160])}
    r = describe_image(str(fp), "Does this cropped image show or contain: %s ? "
                                "Answer yes or no." % str(target or ""))
    text = str(r.get("text") or "")
    low = text.strip().lower()
    yes = low.startswith("yes") or " yes" in low[:20]
    return {"ok": True, "match": bool(yes), "target": str(target or ""),
            "bbox": [x, y, w, h], "crop_path": str(fp),
            "crop_size": [crop.width, crop.height], "text": text[:300],
            "provider": r.get("provider")}
