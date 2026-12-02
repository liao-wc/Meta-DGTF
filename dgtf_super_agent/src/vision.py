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
            x, y, w, h = a, b, c - a, e - b
        else:
            x, y, w, h = a, b, c, e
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


def _ocr_ground(path, target):
    o = ocr_image(path)
    if not o.get("ok"):
        return None
    low = str(target or "").replace(" ", "").lower()
    for ln in o.get("lines") or []:
        if low and low in str(ln["text"]).replace(" ", "").lower():
            r = ln["rect"]
            return {"ok": True, "provider": "ocr_anchor",
                    "text": ln["text"], "bbox": r,
                    "center": [round(float(r.get("x", 0)) +
                                     float(r.get("width", 0)) / 2, 1),
                               round(float(r.get("y", 0)) +
                                     float(r.get("height", 0)) / 2, 1)],
                    "latency": "fast"}
    return None


def ground_image(path, target, prefer_ocr=True):
    if prefer_ocr:
        fast = _ocr_ground(path, target)
        if fast:
            return fast
    st = provider_status()
    if st["configured"] and st.get("provider") in (
            "qwen", "openai", "config", "llama_mtmd"):
        r = _post_vision(
            path, "Locate the button/element labeled '%s'. Output only JSON: "
                  "{\"bbox_2d\":[x1,y1,x2,y2],\"label\":\"%s\"} in image "
                  "pixels." % (target, target), min_tokens=1024)
        if r.get("ok"):
            parsed = _parse_bbox(r.get("text"))
            out = {"ok": True, "provider": "vlm", "raw": r.get("text")}
            if parsed:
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
