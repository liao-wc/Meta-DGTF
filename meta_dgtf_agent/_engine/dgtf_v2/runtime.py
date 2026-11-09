# -*- coding: utf-8 -*-
"""V2 独立运行时：不依赖 V1 MetaDGTF 的 LLM/预检基础设施。"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path


def _read_dotenv(root: Path) -> dict:
    p = root / ".env"
    out = {}
    try:
        for ln in p.read_text(encoding="utf-8", errors="replace").splitlines():
            ln = ln.strip()
            if not ln or ln.startswith("#") or "=" not in ln:
                continue
            k, v = ln.split("=", 1)
            out[k.strip()] = v.strip().strip('"').strip("'")
    except OSError:
        pass
    return out


class V2WebClient:
    """V2 原生联网：DeepSeek /tools/search + /tools/fetch，不依赖 V1 WebSearchClient。"""

    def __init__(self, config: dict, llm, root=None):
        ws = (config.get("web_search") or {})
        self.enabled = bool(ws.get("enabled", False))
        self.backend = str(ws.get("backend") or "deepseek").strip().lower()
        self.api_key = str(getattr(llm, "api_key", "") or "")
        self.timeout = float(ws.get("timeout_seconds") or 30)
        self.calls = 0
        self.fetch_calls = 0
        self.fails = 0
        self.llm = llm

    def search(self, query: str, max_n: int = 8):
        if not self.enabled or self.backend not in ("deepseek", "deepseek_native"):
            return [], "disabled"
        import json as _json
        import urllib.error
        import urllib.request
        self.calls += 1
        body = _json.dumps({"query": str(query)[:128],
                            "count": max(1, min(50, int(max_n))),
                            "need_content": True}).encode("utf-8")
        req = urllib.request.Request(
            "https://api.deepseek.com/v1/tools/search", data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + self.api_key})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                data = _json.loads(r.read().decode("utf-8", "replace"))
        except Exception:  # noqa: BLE001
            self.fails += 1
            return [], "api_error"
        out = []
        for it in (data.get("results") or []):
            if not isinstance(it, dict):
                continue
            claim = str(it.get("summary") or it.get("content") or it.get("snippet") or "").strip()
            url = str(it.get("url") or "")
            if not claim:
                continue
            try:
                auth = int(it.get("authority"))
            except (TypeError, ValueError):
                auth = 3
            out.append({"claim": claim[:600], "title": str(it.get("title") or "")[:200],
                        "url": url[:300], "source": url[:300],
                        "date": str(it.get("date") or ""), "authority": auth,
                        "tier": max(1, min(4, 6 - auth)),
                        "kind": "deepseek-search"})
        if getattr(self.llm, "api_usage", None) is not None:
            self.llm.api_usage["search_calls"] = self.calls
            self.llm.api_usage["web_enabled"] = True
        return out, ("" if out else "empty")

    def fetch(self, url: str) -> dict:
        if not self.enabled or self.backend not in ("deepseek", "deepseek_native"):
            return {}
        import json as _json
        import urllib.request
        self.fetch_calls += 1
        body = _json.dumps({"url": str(url)[:8192]}).encode("utf-8")
        req = urllib.request.Request(
            "https://api.deepseek.com/v1/tools/fetch", data=body,
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + self.api_key})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                d = _json.loads(r.read().decode("utf-8", "replace"))
            if isinstance(d, dict) and str(d.get("content") or "").strip():
                return {"title": str(d.get("title") or ""),
                        "content": str(d.get("content") or ""), "url": str(url)}
        except Exception:  # noqa: BLE001
            pass
        return {}


class V2LLM:
    """V2 原生 LLM 客户端；只做 chat + usage 记账。"""

    def __init__(self, config: dict, root: Path | None = None,
                 thinking: str | None = None):
        self.config = config
        self.thinking = str(thinking or config.get("_v2_thinking") or "disabled").lower()
        api = (config.get("api") or {})
        env = _read_dotenv(root or Path.cwd())
        self.api_key = (str(api.get("key") or "") or
                        os.environ.get("DGTF_API_KEY", "") or
                        env.get("DGTF_API_KEY", "")).strip()
        self.base_url = (str(api.get("base_url") or "") or
                         env.get("DGTF_BASE_URL", "https://api.deepseek.com/v1")).rstrip("/")
        self.model = str(api.get("default_model") or "deepseek-flash")
        self.timeout = float(api.get("timeout") or 240)
        self.total_calls = 0
        self.total_tokens = 0
        self.prompt_tokens = 0
        self.completion_tokens = 0
        self.api_usage = {"search_calls": 0, "fetch_calls": 0,
                          "tools_calls": 0, "web_enabled": False}
        self._client = None
        if not self.api_key:
            raise RuntimeError("V2LLM: 缺少 DGTF_API_KEY")

    def _get_client(self):
        if self._client is None:
            from openai import OpenAI
            self._client = OpenAI(api_key=self.api_key,
                                  base_url=self.base_url,
                                  timeout=self.timeout)
        return self._client

    def chat(self, messages, temperature: float = 0.2,
             max_tokens: int = 1200, tools=None, tool_choice=None,
             json_mode: bool = False, return_message: bool = True):
        """多轮消息 API：供原生 tool_calls 循环使用。"""
        self.total_calls += 1
        req = {"model": self.model, "messages": list(messages or []),
               "temperature": float(temperature),
               "max_tokens": int(max_tokens or 1200)}
        if tools:
            req["tools"] = list(tools)
            if tool_choice:
                req["tool_choice"] = tool_choice
        if json_mode:
            req["response_format"] = {"type": "json_object"}
        if self.thinking in ("on", "enabled", "true", "1"):
            req["extra_body"] = {"thinking": {"type": "enabled"}}
        elif self.thinking in ("off", "disabled", "false", "0"):
            req["extra_body"] = {"thinking": {"type": "disabled"}}
        resp = self._get_client().chat.completions.create(**req)
        try:
            u = getattr(resp, "usage", None)
            pt = int(getattr(u, "prompt_tokens", 0) or 0)
            ct = int(getattr(u, "completion_tokens", 0) or 0)
            self.prompt_tokens += pt
            self.completion_tokens += ct
            self.total_tokens += int(getattr(u, "total_tokens", pt + ct) or (pt + ct))
        except Exception:  # noqa: BLE001
            pass
        msg = resp.choices[0].message
        if return_message:
            return msg
        return str(getattr(msg, "content", "") or "")

    def call(self, system: str, user: str, temperature: float = 0.6,
             max_tokens: int = 1600, json_mode: bool = False,
             stage: str | None = None, cost_stage: str | None = None,
             images=None, tools=None, tool_choice=None,
             return_message=False, **kwargs):
        self.total_calls += 1
        _user = str(user or "")
        if images:
            _content = [{"type": "text", "text": _user}]
            for _im in list(images or []):
                if isinstance(_im, dict) and _im.get("url"):
                    _content.append({"type": "image_url",
                                     "image_url": {"url": str(_im["url"])}})
                elif isinstance(_im, str) and _im:
                    _content.append({"type": "image_url",
                                     "image_url": {"url": _im}})
            req_user = _content
        else:
            req_user = _user
        req = {
            "model": self.model,
            "messages": [{"role": "system", "content": str(system or "")},
                         {"role": "user", "content": req_user}],
            "temperature": float(temperature),
            "max_tokens": int(max_tokens or 1600),
        }
        if tools:
            req["tools"] = list(tools)
            if tool_choice:
                req["tool_choice"] = tool_choice
        if json_mode:
            req["response_format"] = {"type": "json_object"}
        if self.thinking in ("on", "enabled", "true", "1"):
            req["extra_body"] = {"thinking": {"type": "enabled"}}
        elif self.thinking in ("off", "disabled", "false", "0"):
            req["extra_body"] = {"thinking": {"type": "disabled"}}
        resp = self._get_client().chat.completions.create(**req)
        content = ""
        try:
            _msg = resp.choices[0].message
            content = str(_msg.content or "")
        except Exception:  # noqa: BLE001
            _msg = None
            content = ""
        try:
            u = getattr(resp, "usage", None)
            pt = int(getattr(u, "prompt_tokens", 0) or 0)
            ct = int(getattr(u, "completion_tokens", 0) or 0)
            self.prompt_tokens += pt
            self.completion_tokens += ct
            self.total_tokens += int(getattr(u, "total_tokens", pt + ct) or (pt + ct))
        except Exception:  # noqa: BLE001
            pass
        if return_message:
            return _msg
        return content


class V2ToolAgent:
    """模型原生 tool_calls 循环：search / fetch。"""

    TOOLS = [
        {"type": "function", "function": {
            "name": "web_search",
            "description": "联网搜索，返回带 URL 的证据片段",
            "parameters": {"type": "object", "properties": {
                "query": {"type": "string"},
                "max_n": {"type": "integer", "default": 6}},
                "required": ["query"]}}},
        {"type": "function", "function": {
            "name": "web_fetch",
            "description": "抓取单个 URL 的正文",
            "parameters": {"type": "object", "properties": {
                "url": {"type": "string"}}, "required": ["url"]}}},
    ]

    def __init__(self, llm, web):
        self.llm = llm
        self.web = web
        self.trace = []

    def _exec(self, name: str, args: dict) -> str:
        import json as _j
        try:
            if name == "web_search":
                hits, status = self.web.search(str(args.get("query") or ""),
                                               int(args.get("max_n") or 6))
                self.trace.append({"tool": name, "args": args, "status": status,
                                   "n": len(hits)})
                return _j.dumps({"status": status, "results": hits[:8]},
                                ensure_ascii=False)
            if name == "web_fetch":
                page = self.web.fetch(str(args.get("url") or ""))
                self.trace.append({"tool": name, "args": args,
                                   "status": "ok" if page else "empty"})
                return _j.dumps(page, ensure_ascii=False)
        except Exception as exc:  # noqa: BLE001
            self.trace.append({"tool": name, "error": str(exc)[:200]})
            return _j.dumps({"error": str(exc)[:200]})
        return _j.dumps({"error": "unknown_tool"})

    def run(self, question: str, max_turns: int = 3) -> dict:
        import json as _j
        if not getattr(self.web, "enabled", False):
            return {"content": "", "trace": [], "used": False}
        system = ("你是 V2 工具型研究代理。需要外部事实时调用 web_search/web_fetch；"
                  "最后用简洁中文给出证据要点，不要编造。")
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": str(question or "")},
        ]
        for _ in range(max(1, int(max_turns))):
            msg = self.llm.chat(
                messages, 0.2, 1200,
                tools=self.TOOLS, tool_choice="auto", return_message=True)
            if msg is None:
                break
            calls = getattr(msg, "tool_calls", None) or []
            if not calls:
                return {"content": str(getattr(msg, "content", "") or ""),
                        "trace": self.trace, "used": bool(self.trace)}
            messages.append({"role": "assistant", "content": "",
                             "tool_calls": [{
                                 "id": str(c.id), "type": "function",
                                 "function": {"name": c.function.name,
                                              "arguments": c.function.arguments}}
                                 for c in calls]})
            for c in calls:
                try:
                    _args = _j.loads(c.function.arguments or "{}")
                except Exception:  # noqa: BLE001
                    _args = {}
                messages.append({"role": "tool", "tool_call_id": str(c.id),
                                 "content": self._exec(str(c.function.name), _args)})
        # 工具轮次用尽：再要一次最终综合（不再给工具）。
        try:
            msg = self.llm.chat(messages, 0.2, 1200, tools=None,
                                return_message=True)
            return {"content": str(getattr(msg, "content", "") or ""),
                    "trace": self.trace, "used": bool(self.trace), "final": True}
        except Exception as exc:  # noqa: BLE001
            return {"content": "", "trace": self.trace, "used": bool(self.trace),
                    "error": str(exc)[:200]}
