# -*- coding: utf-8 -*-
"""DeepSeek official capabilities bound to SA's own body.

This is the bridge that makes the official API part of Meta-DGTF/SA rather than
a separate chatbot: SA's self-chat fallback, screen vision and tool use all go
through the same official client.
"""
from __future__ import annotations

import base64
import io
import json
import re
import time
from pathlib import Path

from dgtf_engine.sa import deepseek_official as ds

ROOT = Path(__file__).resolve().parents[2]
MEMORY_PATH = ROOT / "dgtf_memory" / "self" / "memory_summary.json"
SYSTEM = (
    "你是 Meta-DGTF Super Agent（SA）本体，运行在用户授权的本机 Windows 电脑上。"
    "你的身体是 Meta-DGTF-道生三阶模型 App + DSH 工具链。"
    "回答要诚实、可执行、简洁；需要本机状态时调用 dgtf_status/read_text_file/"
    "list_directory/search_local_text/get_system_info 工具；需要实时信息时使用联网搜索；"
    "不要假装执行了未执行的操作。"
)


def available() -> bool:
    return ds.available()


def status() -> dict:
    st = ds.status()
    return {"ok": st.get("ok"), "configured": st.get("configured"),
            "base_url": st.get("base_url"), "models": st.get("models") or [],
            "balance": st.get("balance") or {},
            "official_capabilities": {
                "chat": True, "thinking": True, "stream": True,
                "tools": True, "json_mode": True,
                "web_search": True, "read_url": True, "vision": True},
            "used_by": ["self_chat", "screen_vision", "tool_api"]}


def _history(history) -> list:
    out = []
    for m in (history or [])[-12:]:
        if isinstance(m, dict) and m.get("role") in ("user", "assistant") and m.get("content"):
            out.append({"role": m["role"], "content": str(m["content"])[:12000]})
    return out


def memory_context() -> dict:
    try:
        m = json.loads(MEMORY_PATH.read_text(encoding="utf-8"))
    except Exception:
        m = {}
    facts = m.get("facts")
    domains = m.get("domains") or {}
    quiz = m.get("last_quiz") or {}
    skills = m.get("skills") or []
    text = ("SA 自己的长期记忆摘要：已学事实 %s 条，知识域 %s 个，"
            "active 技能 %s 个，最近自测 %s/%s。"
            % (facts, len(domains),
               len([x for x in skills if isinstance(x, dict) and x.get("status") == "active"]),
               quiz.get("score") or "?", quiz.get("total") or "?"))
    if domains:
        top = sorted(domains.items(), key=lambda kv: -int(kv[1] or 0))[:6]
        text += " 主要知识域：" + "、".join("%s(%s)" % (k, v) for k, v in top) + "。"
    return {"ok": bool(m), "text": text, "facts": facts, "domains": domains,
            "quiz": quiz, "path": str(MEMORY_PATH)}


def _need_web(text: str) -> bool:
    return bool(re.search(r"(最新|今天|现在|新闻|实时|价格|查一下|搜一下|搜索|发布|版本|2026)", text or ""))


def answer(text: str, history=None, web: bool | None = None,
           use_tools: bool = True, model: str = ds.DEFAULT_MODEL) -> dict:
    if not available():
        return {"ok": False, "error": "DEEPSEEK_API_KEY 未配置"}
    web = _need_web(text) if web is None else bool(web)
    mem = memory_context()
    system = SYSTEM
    if mem.get("ok"):
        system += "\n\n" + mem["text"] + " 回答时优先使用这些已确认的记忆，不要编造未记录的内容。"
    msgs = [{"role": "system", "content": system}]
    msgs.extend(_history(history))
    msgs.append({"role": "user", "content": str(text or "")})
    t0 = time.time()
    r = ds.chatbot(msgs, model=model, thinking=True, reasoning_effort="high",
                   web_search=web, read_url=True, include_local_tools=use_tools)
    out = {"ok": bool(r.get("ok")), "engine": "deepseek_official",
           "model": r.get("model") or model, "reply": r.get("content") or "",
           "reasoning": r.get("reasoning_content") or "",
           "usage": r.get("usage") or {}, "rounds": r.get("rounds") or [],
           "web_search": web, "memory": {"facts": mem.get("facts"),
                                            "domains": len(mem.get("domains") or {}),
                                            "path": mem.get("path")},
           "elapsed_s": round(time.time() - t0, 2),
           "error": r.get("error")}
    return out


def screenshot_data_url(path: str = "", max_side: int = 1600,
                        quality: int = 85) -> dict:
    try:
        from PIL import Image
        if not path:
            from dgtf_engine.sa import local_vision
            shot = local_vision.screenshot("official")
            path = shot.get("path") or ""
        p = Path(str(path))
        if not p.is_file():
            return {"ok": False, "error": "screenshot_not_found"}
        img = Image.open(p).convert("RGB")
        w, h = img.size
        scale = min(1.0, float(max_side) / max(w, h))
        if scale < 1.0:
            img = img.resize((max(1, int(w * scale)), max(1, int(h * scale))))
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=int(quality))
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return {"ok": True, "data_url": "data:image/jpeg;base64," + b64,
                "path": str(p), "width": img.width, "height": img.height,
                "bytes": len(buf.getvalue())}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


def screen_answer(prompt: str = "看看当前屏幕，用中文说明你看到了什么关键内容。",
                  model: str = ds.DEFAULT_MODEL) -> dict:
    shot = screenshot_data_url()
    if not shot.get("ok"):
        return {"ok": False, "engine": "deepseek_official",
                "error": "screenshot:" + str(shot.get("error"))}
    msgs = [{"role": "system", "content": SYSTEM},
            {"role": "user", "content": str(prompt or "")}]
    r = ds.chatbot(msgs, model=model, thinking=False, reasoning_effort="none",
                   web_search=False, read_url=False, include_local_tools=False,
                   image_data_url=shot["data_url"])
    return {"ok": bool(r.get("ok")), "engine": "deepseek_official_vision",
            "model": r.get("model") or model, "reply": r.get("content") or "",
            "reasoning": r.get("reasoning_content") or "",
            "usage": r.get("usage") or {}, "screenshot": shot,
            "error": r.get("error")}


__all__ = ["available", "status", "answer", "screen_answer", "screenshot_data_url",
           "memory_context"]
