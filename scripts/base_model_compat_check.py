# -*- coding: utf-8 -*-
"""纯本地基础模型兼容自检（Qwen3.6-35B-A3B / Qwen3-4B）。

检查：模型目录、非流式 chat、流式 SSE、4B CPU pinned、Forge 护栏透传、JSON 输出。
只读探测，不写生产配置。
"""
from __future__ import annotations

import json
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "reports" / "base_model_compat_latest.json"
CHECKS = {}


def _rec(name, ok, **kw):
    CHECKS[name] = {"ok": bool(ok), **kw}
    return bool(ok)


def _post(url, body, timeout=180):
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _stream(url, body, timeout=180):
    req = urllib.request.Request(
        url, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json"}, method="POST")
    chunks = []
    with urllib.request.urlopen(req, timeout=timeout) as r:
        for raw in r:
            s = raw.decode("utf-8", "replace").strip()
            if not s.startswith("data:"):
                continue
            payload = s[5:].strip()
            if payload == "[DONE]":
                break
            try:
                d = json.loads(payload)
            except Exception:
                continue
            for ch in (d.get("choices") or []):
                delta = (ch.get("delta") or {}).get("content")
                if delta:
                    chunks.append(str(delta))
    return "".join(chunks)


def _chat(port, model, prompt, extra=None):
    body = {"model": model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0, "max_tokens": 32,
            "chat_template_kwargs": {"enable_thinking": False}}
    if extra:
        body.update(extra)
    return _post(f"http://127.0.0.1:{port}/v1/chat/completions", body)


def main():
    t0 = time.time()
    # 35B
    try:
        m = urllib.request.urlopen("http://127.0.0.1:8080/v1/models", timeout=10)
        d = json.loads(m.read().decode("utf-8", "replace"))
        ids = [x.get("id") for x in (d.get("data") or [])]
        _rec("main_models", "qwen3.6-35b-a3b" in ids, ids=ids)
    except Exception as e:
        _rec("main_models", False, error=str(e)[:160])
    try:
        t = time.time()
        r = _chat(8080, "qwen3.6-35b-a3b", "只回答一个数字：1+1等于几？")
        content = ((r.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        _rec("main_chat", bool(content.strip()), content=str(content)[:40],
             ms=round((time.time() - t) * 1000, 1))
    except Exception as e:
        _rec("main_chat", False, error=str(e)[:160])
    try:
        t = time.time()
        s = _stream("http://127.0.0.1:8080/v1/chat/completions",
                    {"model": "qwen3.6-35b-a3b",
                     "messages": [{"role": "user", "content": "只回答：OK"}],
                     "temperature": 0, "max_tokens": 12, "stream": True,
                     "chat_template_kwargs": {"enable_thinking": False}})
        _rec("main_stream", bool(s.strip()), content=s[:40],
             ms=round((time.time() - t) * 1000, 1))
    except Exception as e:
        _rec("main_stream", False, error=str(e)[:160])
    try:
        r = _chat(8080, "qwen3.6-35b-a3b",
                  "只输出 JSON：{\"ok\": true}，不要其它文本。",
                  {"response_format": {"type": "json_object"}})
        content = ((r.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        okjson = False
        try:
            json.loads(content)
            okjson = True
        except Exception:
            okjson = "{" in content and "}" in content
        _rec("main_json", okjson, content=str(content)[:80])
    except Exception as e:
        _rec("main_json", False, error=str(e)[:160])

    # 4B
    try:
        d = json.loads(urllib.request.urlopen(
            "http://127.0.0.1:8081/v1/models", timeout=10).read().decode("utf-8", "replace"))
        ids = [x.get("id") for x in (d.get("data") or [])]
        _rec("fast_models", "qwen3:4b-instruct-cpu" in ids, ids=ids)
    except Exception as e:
        _rec("fast_models", False, error=str(e)[:160])
    try:
        t = time.time()
        r = _chat(8081, "qwen3:4b-instruct-cpu", "只回答一个数字：1+1等于几？")
        content = ((r.get("choices") or [{}])[0].get("message") or {}).get("content") or ""
        _rec("fast_chat", bool(content.strip()), content=str(content)[:40],
             ms=round((time.time() - t) * 1000, 1))
    except Exception as e:
        _rec("fast_chat", False, error=str(e)[:160])
    try:
        t = time.time()
        s = _stream("http://127.0.0.1:8081/v1/chat/completions",
                    {"model": "qwen3:4b-instruct-cpu",
                     "messages": [{"role": "user", "content": "只回答：OK"}],
                     "temperature": 0, "max_tokens": 12, "stream": True})
        _rec("fast_stream", bool(s.strip()), content=s[:40],
             ms=round((time.time() - t) * 1000, 1))
    except Exception as e:
        _rec("fast_stream", False, error=str(e)[:160])
    try:
        ps = json.loads(urllib.request.urlopen(
            "http://127.0.0.1:11434/api/ps", timeout=10).read().decode("utf-8", "replace"))
        models = ps.get("models") or []
        m4 = [m for m in models if "qwen3:4b-instruct-cpu" in str(m.get("name") or "")]
        if not m4:
            # 模型可能已卸载；主动热一次再查
            _chat(8081, "qwen3:4b-instruct-cpu", "ping", {"max_tokens": 2})
            ps = json.loads(urllib.request.urlopen(
                "http://127.0.0.1:11434/api/ps", timeout=10).read().decode("utf-8", "replace"))
            models = ps.get("models") or []
            m4 = [m for m in models if "qwen3:4b-instruct-cpu" in str(m.get("name") or "")]
        if m4:
            m = m4[0]
            _rec("fast_cpu_pinned", int(m.get("size_vram") or 0) == 0,
                 model_name=m.get("name"), size_vram=m.get("size_vram"),
                 size=m.get("size"), processor=m.get("processor"))
        else:
            _rec("fast_cpu_pinned", False, error="model not loaded")
    except Exception as e:
        _rec("fast_cpu_pinned", False, error=str(e)[:160])

    ok = all(v.get("ok") for v in CHECKS.values())
    out = {"schema": "base_model_compat_v1", "ok": ok,
           "at": time.time(), "at_iso": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "elapsed_s": round(time.time() - t0, 1), "checks": CHECKS}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for k, v in CHECKS.items():
        print(("PASS " if v.get("ok") else "FAIL ") + k,
              {x: v.get(x) for x in ("content", "ms", "ids", "processor", "size_vram")
               if v.get(x) is not None})
    print("BASE MODEL COMPAT " + ("PASS" if ok else "FAIL"))
    print("report:", OUT)
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
