# -*- coding: utf-8 -*-
"""Official DeepSeek API client: chat, thinking, tools, web search, search/fetch.

Built for Meta-DGTF's Chatbot. The API key is read from DEEPSEEK_API_KEY or
the project .env; it is never returned to callers or written to logs.
"""
from __future__ import annotations

import json
import os
import platform
import re
import ssl
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = (os.getenv("DEEPSEEK_BASE_URL") or "https://api.deepseek.com").rstrip("/")
MODELS = ("deepseek-flash", "deepseek-v4-pro")
DEFAULT_MODEL = "deepseek-flash"
_LOCAL_TOOLS = {}


def _env() -> dict:
    out = {}
    for key in ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL"):
        if os.getenv(key):
            out[key] = os.getenv(key)
    p = ROOT / ".env"
    try:
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k = k.strip()
            if k in ("DEEPSEEK_API_KEY", "DEEPSEEK_BASE_URL") and k not in out:
                out[k] = v.strip().strip('"').strip("'")
    except Exception:
        pass
    return out


def _key() -> str:
    return str(_env().get("DEEPSEEK_API_KEY") or "")


def _base() -> str:
    return str(_env().get("DEEPSEEK_BASE_URL") or BASE).rstrip("/")


def available() -> bool:
    return bool(_key())


def _http(path: str, payload=None, method="GET", timeout=90) -> dict:
    key = _key()
    if not key:
        return {"ok": False, "error": "DEEPSEEK_API_KEY 未配置"}
    url = _base() + path
    data = None
    headers = {"Authorization": "Bearer " + key, "Content-Type": "application/json"}
    if payload is not None:
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    last = None
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, data=data, headers=headers, method=method)
            with urllib.request.urlopen(req, context=ssl.create_default_context(),
                                        timeout=timeout) as resp:
                raw = resp.read().decode("utf-8", errors="replace")
                return {"ok": True, "status": resp.status,
                        "data": json.loads(raw) if raw else {}}
        except urllib.error.HTTPError as exc:
            body = ""
            try:
                body = exc.read().decode("utf-8", errors="replace")[:1200]
            except Exception:
                pass
            last = {"ok": False, "status": exc.code, "error": body or str(exc)}
            if exc.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(1.2 * (attempt + 1))
                continue
            break
        except Exception as exc:  # noqa: BLE001
            last = {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}
            if attempt < 2:
                time.sleep(1.0)
    return last or {"ok": False, "error": "unknown"}


def models() -> dict:
    r = _http("/models", timeout=30)
    if not r.get("ok"):
        return r
    data = (r.get("data") or {}).get("data") or []
    out = []
    for m in data:
        if not isinstance(m, dict):
            continue
        eff = m.get("effort") or {}
        out.append({"id": m.get("id"), "name": m.get("name") or m.get("id"),
                    "context_window": m.get("context_window"),
                    "max_output_tokens": m.get("max_output_tokens"),
                    "input_modalities": m.get("input_modalities") or ["text"],
                    "output_modalities": m.get("output_modalities") or ["text"],
                    "effort": eff,
                    "capabilities": {
                        "chat": True, "stream": True, "tools": True,
                        "json_mode": True, "thinking": bool(eff.get("supported_levels")),
                        "vision": "image" in (m.get("input_modalities") or []),
                    }})
    return {"ok": True, "models": out, "base_url": _base()}


def balance() -> dict:
    r = _http("/user/balance", timeout=30)
    if not r.get("ok"):
        return r
    return {"ok": True, **(r.get("data") or {})}


def status() -> dict:
    ms = models()
    bal = balance()
    return {"ok": bool(ms.get("ok")), "configured": available(),
            "base_url": _base(), "models": ms.get("models") or [],
            "models_error": ms.get("error"), "balance": bal,
            "server_tools": [{"type": "deepseek_web_search", "label": "联网搜索/深度思考搜索"},
                             {"type": "deepseek_read_url", "label": "阅读用户消息中的链接"}],
            "local_tools": tools_schema()}


def _clean_messages(messages) -> list:
    out = []
    for m in messages or []:
        if not isinstance(m, dict):
            continue
        role = str(m.get("role") or "user")
        if role not in ("system", "user", "assistant", "tool"):
            role = "user"
        item = {"role": role, "content": m.get("content", "")}
        if m.get("name"):
            item["name"] = m["name"]
        if role == "assistant" and m.get("tool_calls"):
            item["tool_calls"] = m["tool_calls"]
        if role == "assistant" and m.get("server_tool_calls"):
            item["server_tool_calls"] = m["server_tool_calls"]
        if role == "tool" and m.get("tool_call_id"):
            item["tool_call_id"] = m["tool_call_id"]
        out.append(item)
    return out


def chat(messages, model=DEFAULT_MODEL, thinking=True, reasoning_effort="high",
         tools=None, tool_choice=None, response_format=None, max_tokens=None,
         temperature=None, stream=False, timeout=180) -> dict:
    payload = {"model": model or DEFAULT_MODEL,
               "messages": _clean_messages(messages),
               "stream": bool(stream)}
    if thinking is not None:
        payload["thinking"] = {"type": "enabled" if thinking else "disabled"}
    if reasoning_effort:
        payload["reasoning_effort"] = str(reasoning_effort)
    if tools:
        payload["tools"] = tools
    if tool_choice is not None:
        payload["tool_choice"] = tool_choice
    if response_format:
        payload["response_format"] = response_format
    if max_tokens:
        payload["max_tokens"] = int(max_tokens)
    if temperature is not None:
        payload["temperature"] = float(temperature)
    if stream:
        return _stream(payload, timeout=timeout)
    r = _http("/chat/completions", payload, "POST", timeout=timeout)
    if not r.get("ok"):
        return r
    data = r.get("data") or {}
    choice = (data.get("choices") or [{}])[0]
    msg = choice.get("message") or {}
    return {"ok": True, "data": data, "id": data.get("id"),
            "model": data.get("model"), "content": msg.get("content") or "",
            "reasoning_content": msg.get("reasoning_content") or "",
            "tool_calls": msg.get("tool_calls") or [],
            "server_tool_calls": msg.get("server_tool_calls") or [],
            "finish_reason": choice.get("finish_reason"),
            "usage": data.get("usage") or {}}


def _stream(payload: dict, timeout=180):
    """Yield event dicts from the SSE stream."""
    key = _key()
    if not key:
        yield {"type": "error", "error": "DEEPSEEK_API_KEY 未配置"}
        return
    req = urllib.request.Request(_base() + "/chat/completions",
                                 data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                                 headers={"Authorization": "Bearer " + key,
                                          "Content-Type": "application/json"},
                                 method="POST")
    try:
        with urllib.request.urlopen(req, context=ssl.create_default_context(),
                                    timeout=timeout) as resp:
            for raw in resp:
                line = raw.decode("utf-8", errors="replace").strip()
                if not line or not line.startswith("data:"):
                    continue
                body = line[5:].strip()
                if body == "[DONE]":
                    yield {"type": "done"}
                    return
                try:
                    obj = json.loads(body)
                except Exception:
                    continue
                choice = (obj.get("choices") or [{}])[0]
                delta = choice.get("delta") or {}
                yield {"type": "chunk", "content": delta.get("content") or "",
                       "reasoning_content": delta.get("reasoning_content") or "",
                       "tool_calls": delta.get("tool_calls") or [],
                       "finish_reason": choice.get("finish_reason"),
                       "usage": obj.get("usage") or {},
                       "server_tool_calls": delta.get("server_tool_calls") or []}
            yield {"type": "done"}
    except Exception as exc:  # noqa: BLE001
        yield {"type": "error", "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


# ── local function tools ────────────────────────────────────────────────
def _root_path(value: str) -> Path:
    p = Path(str(value or ".")).expanduser()
    if not p.is_absolute():
        p = ROOT / p
    p = p.resolve()
    if p != ROOT and ROOT not in p.parents:
        raise ValueError("path outside project root")
    return p


def _tool_dgtf_status(args=None):
    from dgtf_super_agent.src import self_kernel
    from dgtf_engine.sa import learning_agenda
    from dgtf_engine.sa import self_feedback
    try:
        sk = self_kernel.status()
    except Exception as exc:
        sk = {"error": str(exc)[:200]}
    try:
        la = learning_agenda.status()
    except Exception as exc:
        la = {"error": str(exc)[:200]}
    return {"self": sk.get("state", {}).get("identity") or sk.get("state"),
            "facts": la.get("facts_count"), "stage": la.get("stage"),
            "learning": {"runs": la.get("runs"), "last_result": la.get("last_result")},
            "feedback": self_feedback.status()}


def _tool_read_file(args):
    p = _root_path(str((args or {}).get("path") or ""))
    if not p.is_file():
        return {"ok": False, "error": "not_a_file", "path": str(p)}
    limit = max(1, min(int((args or {}).get("max_chars") or 20000), 60000))
    text = p.read_text(encoding="utf-8", errors="replace")[:limit]
    return {"ok": True, "path": str(p), "chars": len(text), "content": text}


def _tool_list_dir(args):
    p = _root_path(str((args or {}).get("path") or "."))
    if not p.is_dir():
        return {"ok": False, "error": "not_a_directory", "path": str(p)}
    rows = []
    for child in sorted(p.iterdir(), key=lambda x: x.name.lower())[:200]:
        rows.append({"name": child.name, "dir": child.is_dir(),
                     "bytes": child.stat().st_size if child.is_file() else 0})
    return {"ok": True, "path": str(p), "entries": rows}


def _tool_search_text(args):
    q = str((args or {}).get("query") or "").strip()
    if not q:
        return {"ok": False, "error": "query_required"}
    limit = max(1, min(int((args or {}).get("limit") or 20), 50))
    hits = []
    exts = {".py", ".md", ".json", ".txt", ".yml", ".yaml", ".js", ".html", ".css"}
    for p in ROOT.rglob("*"):
        if len(hits) >= limit:
            break
        try:
            if not p.is_file() or p.suffix.lower() not in exts:
                continue
            if p.stat().st_size > 2_000_000:
                continue
            for i, line in enumerate(p.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                if q.lower() in line.lower():
                    hits.append({"path": str(p.relative_to(ROOT)), "line": i,
                                 "text": line.strip()[:300]})
                    break
        except Exception:
            continue
    return {"ok": True, "query": q, "hits": hits, "count": len(hits)}


def _tool_system_info(args=None):
    out = {"os": platform.platform(), "python": platform.python_version(),
           "machine": platform.machine(), "cwd": str(ROOT)}
    try:
        import psutil
        out["cpu_count"] = psutil.cpu_count(logical=True)
        out["memory_gb"] = round(psutil.virtual_memory().total / (1024 ** 3), 2)
        out["disk_d_gb_free"] = round(psutil.disk_usage("D:/").free / (1024 ** 3), 2)
    except Exception:
        pass
    return out


def _tool_web_search(args):
    return search(str((args or {}).get("query") or ""),
                  count=int((args or {}).get("count") or 5),
                  need_content=bool((args or {}).get("need_content")))


def _tool_fetch_url(args):
    return fetch(str((args or {}).get("url") or ""))


def _tool_check_network(args=None):
    from dgtf_engine.sa import software_manager
    return software_manager.network()


def _tool_install_python(args):
    from dgtf_engine.sa import software_manager
    return software_manager.pip_install((args or {}).get("specs") or [], timeout=600)


def _tool_search_software(args):
    from dgtf_engine.sa import software_manager
    return software_manager.winget_search(str((args or {}).get("query") or ""))


def _tool_repair_dependency(args):
    from dgtf_super_agent.src import failure_repair
    return failure_repair.repair(str((args or {}).get("error") or ""),
                                 str((args or {}).get("command") or ""))


def tools_schema() -> list:
    return [
        {"type": "function", "function": {
            "name": "dgtf_status", "description": "读取 SA/Meta-DGTF 自身状态、学习事实与反馈轮次",
            "parameters": {"type": "object", "properties": {}, "required": []}}},
        {"type": "function", "function": {
            "name": "read_text_file", "description": "读取项目内文本文件（只读，限制长度）",
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string", "description": "相对项目根目录的路径"},
                "max_chars": {"type": "integer", "minimum": 1, "maximum": 60000}},
                "required": ["path"]}}},
        {"type": "function", "function": {
            "name": "list_directory", "description": "列出项目内目录条目",
            "parameters": {"type": "object", "properties": {
                "path": {"type": "string", "description": "相对项目根目录的路径"}},
                "required": ["path"]}}},
        {"type": "function", "function": {
            "name": "search_local_text", "description": "在项目源码/文档中搜索文本",
            "parameters": {"type": "object", "properties": {
                "query": {"type": "string"}, "limit": {"type": "integer"}},
                "required": ["query"]}}},
        {"type": "function", "function": {
            "name": "get_system_info", "description": "读取本机 OS/CPU/内存/磁盘信息",
            "parameters": {"type": "object", "properties": {}, "required": []}}},
        {"type": "function", "function": {
            "name": "deepseek_search", "description": "调用 DeepSeek 官方网页搜索 API",
            "parameters": {"type": "object", "properties": {
                "query": {"type": "string"}, "count": {"type": "integer"},
                "need_content": {"type": "boolean"}}, "required": ["query"]}}},
        {"type": "function", "function": {
            "name": "deepseek_fetch", "description": "调用 DeepSeek 官方网页抓取 API 读取链接",
            "parameters": {"type": "object", "properties": {
                "url": {"type": "string"}}, "required": ["url"]}}},
        {"type": "function", "function": {
            "name": "check_network", "description": "检查本机能否访问 PyPI/DeepSeek 等网站",
            "parameters": {"type": "object", "properties": {},
                            "required": []}}},
        {"type": "function", "function": {
            "name": "install_python_package",
            "description": "把 Python 包安装到隔离目录 D:\\DGTF_runtime_deps\\sa_packages 并验证导入",
            "parameters": {"type": "object", "properties": {
                "specs": {"type": "array", "items": {"type": "string"}}},
                "required": ["specs"]}}},
        {"type": "function", "function": {
            "name": "search_software", "description": "用 winget 搜索可安装的软件包",
            "parameters": {"type": "object", "properties": {
                "query": {"type": "string"}}, "required": ["query"]}}},
        {"type": "function", "function": {
            "name": "repair_dependency",
            "description": "根据真实错误自动诊断缺失 Python 模块/命令/网络并安装依赖",
            "parameters": {"type": "object", "properties": {
                "error": {"type": "string"},
                "command": {"type": "string"}}, "required": ["error"]}}},
    ]


def run_tool(name: str, args: dict) -> dict:
    name = str(name or "")
    fn = {"dgtf_status": _tool_dgtf_status, "read_text_file": _tool_read_file,
          "list_directory": _tool_list_dir, "search_local_text": _tool_search_text,
          "get_system_info": _tool_system_info, "deepseek_search": _tool_web_search,
          "deepseek_fetch": _tool_fetch_url, "check_network": _tool_check_network,
          "install_python_package": _tool_install_python,
          "search_software": _tool_search_software,
          "repair_dependency": _tool_repair_dependency}.get(name)
    if not fn:
        return {"ok": False, "error": "unknown_tool:" + name}
    try:
        return fn(args or {})
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])}


def search(query: str, count: int = 10, need_content: bool = False) -> dict:
    r = _http("/v1/tools/search", {"query": str(query)[:128], "count": int(count),
                                   "need_content": bool(need_content)},
              "POST", timeout=60)
    if not r.get("ok"):
        return r
    data = r.get("data") or {}
    return {"ok": True, "results": data.get("results") or [],
            "count": len(data.get("results") or [])}


def fetch(url: str) -> dict:
    r = _http("/v1/tools/fetch", {"url": str(url)[:8192]}, "POST", timeout=90)
    if not r.get("ok"):
        return r
    data = r.get("data") or {}
    return {"ok": True, "title": data.get("title") or "",
            "content": data.get("content") or ""}


def chat_with_tools(messages, model=DEFAULT_MODEL, thinking=True,
                    reasoning_effort="high", include_local_tools=True,
                    extra_tools=None, max_rounds=4) -> dict:
    msgs = _clean_messages(messages)
    tools = tools_schema() if include_local_tools else []
    tools = list(tools or []) + list(extra_tools or [])
    tools = tools or None
    rounds = []
    for _round in range(max_rounds):
        r = chat(msgs, model=model, thinking=thinking,
                 reasoning_effort=reasoning_effort, tools=tools)
        if not r.get("ok"):
            return r
        calls = r.get("tool_calls") or []
        if not calls:
            r["rounds"] = rounds
            return r
        msgs.append({"role": "assistant", "content": r.get("content") or "",
                     "tool_calls": calls})
        for call in calls:
            fn = (call.get("function") or {})
            name = str(fn.get("name") or "")
            try:
                args = json.loads(fn.get("arguments") or "{}")
            except Exception:
                args = {}
            res = run_tool(name, args if isinstance(args, dict) else {})
            rounds.append({"name": name, "args": args, "result": res})
            msgs.append({"role": "tool", "tool_call_id": call.get("id"),
                         "content": json.dumps(res, ensure_ascii=False)[:20000]})
    last = chat(msgs, model=model, thinking=thinking,
                reasoning_effort=reasoning_effort)
    if last.get("ok"):
        last["rounds"] = rounds
    return last


def chatbot(messages, model=DEFAULT_MODEL, thinking=True, reasoning_effort="high",
            web_search=False, read_url=False, include_local_tools=True,
            json_mode=False, image_data_url="", max_tokens=None) -> dict:
    msgs = _clean_messages(messages)
    if image_data_url:
        for m in reversed(msgs):
            if m.get("role") == "user":
                m["content"] = [{"type": "text", "text": str(m.get("content") or "")},
                                {"type": "image_url",
                                 "image_url": {"url": image_data_url, "detail": "high"}}]
                break
    server_tools = []
    if web_search:
        server_tools.append({"type": "deepseek_web_search"})
    if read_url:
        server_tools.append({"type": "deepseek_read_url"})
    if include_local_tools:
        tools = tools_schema() + server_tools
    else:
        tools = server_tools or None
    if include_local_tools:
        return chat_with_tools(msgs, model=model, thinking=thinking,
                               reasoning_effort=reasoning_effort,
                               include_local_tools=True, extra_tools=server_tools)
    r = chat(msgs, model=model, thinking=thinking,
             reasoning_effort=reasoning_effort, tools=tools,
             response_format={"type": "json_object"} if json_mode else None,
             max_tokens=max_tokens)
    if r.get("ok"):
        r["rounds"] = []
    return r


def _stream_payload(messages, model=DEFAULT_MODEL, thinking=True,
                    reasoning_effort="high", web_search=False, read_url=False,
                    max_tokens=None):
    tools = []
    if web_search:
        tools.append({"type": "deepseek_web_search"})
    if read_url:
        tools.append({"type": "deepseek_read_url"})
    payload = {"model": model or DEFAULT_MODEL,
               "messages": _clean_messages(messages), "stream": True}
    if thinking is not None:
        payload["thinking"] = {"type": "enabled" if thinking else "disabled"}
    if reasoning_effort:
        payload["reasoning_effort"] = str(reasoning_effort)
    if tools:
        payload["tools"] = tools
    if max_tokens:
        payload["max_tokens"] = int(max_tokens)
    return payload


def stream_chat(messages, model=DEFAULT_MODEL, thinking=True,
                reasoning_effort="high", web_search=False, read_url=False,
                max_tokens=None):
    return _stream(_stream_payload(messages, model=model, thinking=thinking,
                                   reasoning_effort=reasoning_effort,
                                   web_search=web_search, read_url=read_url,
                                   max_tokens=max_tokens))


__all__ = ["available", "status", "models", "balance", "chat", "chat_with_tools",
           "stream_chat",
           "chatbot", "tools_schema", "run_tool", "search", "fetch", "DEFAULT_MODEL"]
