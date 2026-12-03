# -*- coding: utf-8 -*-
"""OpenAI-compatible LLM client：真实 LLM 注入点，不在导入时联网。"""
from __future__ import annotations

import json
import os
import urllib.request


# Single credential policy: make the Super-Agent key available to every
# OpenAI-compatible client, including standalone runner imports.
try:
    from dgtf_app import llm_credentials as _llm_credentials
    _llm_credentials.apply_env()
except Exception:
    _llm_credentials = None


_LLM_CACHE_STATS = {"calls": 0, "hit": 0, "miss": 0}



_BUDGET_STATE = {"day": "", "remote": 0, "total": 0}


def _today():
    import time as _time
    return _time.strftime("%Y-%m-%d")


def budget_stats():
    remote_limit, total_limit = _budget_limits()
    data = _ledger_read() if (remote_limit or total_limit) else {}
    if str(data.get("day") or "") == _today() and data:
        return {"day": data.get("day"), "remote_calls": int(data.get("remote") or 0),
                "total_calls": int(data.get("total") or 0),
                "remote_daily_limit": remote_limit,
                "llm_daily_limit": total_limit, "source": "ledger"}
    return {"day": _BUDGET_STATE["day"],
            "remote_calls": _BUDGET_STATE["remote"],
            "total_calls": _BUDGET_STATE["total"],
            "remote_daily_limit": remote_limit,
            "llm_daily_limit": total_limit, "source": "memory"}



def _budget_ledger_path():
    from pathlib import Path
    override = str(os.getenv("DGTF_BUDGET_LEDGER", "") or "").strip()
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[2] / "dgtf_memory" / "cache" / "llm_budget.json"


def _budget_limits():
    return (int(os.getenv("DGTF_REMOTE_DAILY_LIMIT", "0") or 0),
            int(os.getenv("DGTF_LLM_DAILY_LIMIT", "0") or 0))


def _ledger_read():
    import json as _json
    try:
        p = _budget_ledger_path()
        if not p.is_file():
            return {}
        d = _json.loads(p.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def _ledger_write(data):
    import json as _json
    try:
        p = _budget_ledger_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(p.suffix + ".tmp")
        tmp.write_text(_json.dumps(data, ensure_ascii=False), encoding="utf-8")
        tmp.replace(p)
    except Exception:
        pass

def _budget_reserve(remote):
    day = _today()
    remote_limit, total_limit = _budget_limits()
    # 有预算上限时使用跨进程持久账本；否则只在内存计数，避免每次调用写盘。
    if (remote_limit or total_limit) and str(os.getenv(
            "DGTF_BUDGET_PERSIST", "1")).lower() not in ("0", "false", "off", "no"):
        try:
            from dgtf_super_agent.src.cost_optimizer import key_lock
            root = _budget_ledger_path().parents[2]
            with key_lock(root, "llm_budget", timeout=10):
                data = _ledger_read()
                if str(data.get("day") or "") != day:
                    data = {"day": day, "remote": 0, "total": 0}
                total = int(data.get("total") or 0)
                remote_n = int(data.get("remote") or 0)
                if total_limit and total >= total_limit:
                    raise RuntimeError("llm_daily_budget_exceeded")
                if remote and remote_limit and remote_n >= remote_limit:
                    raise RuntimeError("remote_daily_budget_exceeded")
                data["total"] = total + 1
                data["remote"] = remote_n + (1 if remote else 0)
                _ledger_write(data)
                _BUDGET_STATE.update({"day": day,
                                      "remote": int(data["remote"]),
                                      "total": int(data["total"])})
                return
        except RuntimeError:
            raise
        except Exception:
            pass
    if _BUDGET_STATE["day"] != day:
        _BUDGET_STATE.update({"day": day, "remote": 0, "total": 0})
    if total_limit and _BUDGET_STATE["total"] >= total_limit:
        raise RuntimeError("llm_daily_budget_exceeded")
    if remote and remote_limit and _BUDGET_STATE["remote"] >= remote_limit:
        raise RuntimeError("remote_daily_budget_exceeded")
    _BUDGET_STATE["total"] += 1
    if remote:
        _BUDGET_STATE["remote"] += 1

def cache_stats() -> dict:
    """进程内统计：本次进程所有 LLM 调用的缓存命中 token 数。"""
    return dict(_LLM_CACHE_STATS)


class OpenAICompatibleClient:
    def __init__(self, base_url: str | None = None, model: str = "deepseek-chat",
                 api_key_env: str = "DEEPSEEK_API_KEY", timeout: float = 120.0):
        self.last_usage = {}
        self.total_tokens = 0
        self.cache_hit_tokens = 0
        self.cache_miss_tokens = 0
        _default_base = base_url or os.getenv("DGTF_LLM_BASE_URL") or ""
        if not _default_base:
            try:
                from dgtf_app import llm_credentials as _lc
                _default_base = _lc.base_url()
            except Exception:
                try:
                    from dgtf_app import local_only as _lo
                    _default_base = _lo.local_base() if _lo.enabled() else                         "https://api.deepseek.com/v1"
                except Exception:  # noqa: BLE001
                    _default_base = "https://api.deepseek.com/v1"
        self.base_url = _default_base.rstrip("/")
        self.model = model
        self.api_key_env = api_key_env
        self.timeout = float(timeout)
        self.max_tokens = 0

    @property
    def url(self) -> str:
        return self.base_url + "/chat/completions"

    def body(self, system: str, user: str, json_mode: bool = False) -> dict:
        b = {"model": self.model,
             "messages": [{"role": "system", "content": system},
                          {"role": "user", "content": user}],
             "temperature": 0.2}
        if json_mode:
            b["response_format"] = {"type": "json_object"}
        return b

    def _key(self):
        key = os.getenv(self.api_key_env, "").strip()
        if key or self._is_local():
            return key
        for name in ("Super_Agent_API_KEY", "Super-Agent_API_KEY",
                     "DGTF_API_KEY", "DEEPSEEK_API_KEY",
                     "OPENAI_API_KEY"):
            val = os.getenv(name, "").strip()
            if val:
                return val
        try:
            from dgtf_app import llm_credentials as _lc
            return _lc.api_key()
        except Exception:
            return ""

    def _is_local(self):
        return "127.0.0.1" in self.base_url or "localhost" in self.base_url

    def chat(self, messages, temperature: float = 0.2, max_tokens: int | None = None,
             **kwargs) -> object:
        """OpenAI-compatible chat, including tool_calls parsing."""
        from types import SimpleNamespace
        _budget_reserve(not self._is_local())
        key = self._key()
        if not key and not self._is_local():
            raise RuntimeError("LLM API key missing: " + self.api_key_env)
        body = {"model": self.model, "messages": list(messages or []),
                "temperature": float(temperature)}
        # ★ DeepSeek 官方思考模式：thinking + reasoning_effort。
        #   官方默认开启思考；显式传 disabled 可关（简单问答/省 token）。
        _thinking = kwargs.get("thinking")
        if _thinking in ("enabled", "disabled"):
            body["thinking"] = {"type": _thinking}
        _effort = str(kwargs.get("reasoning_effort") or "").strip()
        if _effort in ("low", "high", "max"):
            body["reasoning_effort"] = _effort
        # 思考模式不支持 temperature（官方：设置不报错但不生效）→ 显式移除更干净
        if body.get("thinking", {}).get("type") == "enabled":
            body.pop("temperature", None)
        if max_tokens:
            body["max_tokens"] = int(max_tokens)
        if kwargs.get("tools"):
            _tl = list(kwargs["tools"])
            body["tools"] = _tl
            # ★ 服务端工具（deepseek_web_search / deepseek_read_url）不能设 tool_choice，
            #   官方明确「tool_choice 不能指定这两个工具」，传了会 400。
            _is_server_tool = any(
                str((x or {}).get("type") or "").startswith("deepseek_")
                for x in _tl if isinstance(x, dict))
            if not _is_server_tool:
                body["tool_choice"] = kwargs.get("tool_choice") or "auto"
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if key:
            headers["Authorization"] = "Bearer " + key
        req = urllib.request.Request(self.url, data=data, headers=headers,
                                     method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            d = json.loads(resp.read().decode("utf-8", "replace"))
        usage = dict(d.get("usage") or {})
        self.last_usage = usage
        self.total_tokens += int(usage.get("total_tokens") or (
            int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)))
        self.cache_hit_tokens += int(usage.get("prompt_cache_hit_tokens") or 0)
        self.cache_miss_tokens += int(usage.get("prompt_cache_miss_tokens") or 0)
        _LLM_CACHE_STATS["calls"] += 1
        _LLM_CACHE_STATS["hit"] += int(usage.get("prompt_cache_hit_tokens") or 0)
        _LLM_CACHE_STATS["miss"] += int(usage.get("prompt_cache_miss_tokens") or 0)
        try:
            from dgtf_super_agent.src.cost_dashboard import record_usage
            record_usage(self.model, usage, not self._is_local())
        except Exception:
            pass
        message = ((d.get("choices") or [{}])[0].get("message") or {})
        content = str(message.get("content") or "")
        tools = []
        for item in (message.get("tool_calls") or []):
            fn = item.get("function") or {}
            tools.append(SimpleNamespace(
                id=str(item.get("id") or ""), type=str(item.get("type") or "function"),
                function=SimpleNamespace(
                    name=str(fn.get("name") or ""),
                    arguments=fn.get("arguments") or "{}")))
        return SimpleNamespace(content=content, tool_calls=tools, usage=usage,
                               # 官方思考模式的推理内容（不混进正式答案）
                               reasoning_content=str(message.get("reasoning_content") or ""),
                               # 服务端联网工具的调用轨迹与引用（web_tools 用）
                               server_tool_calls=message.get("server_tool_calls") or [],
                               annotations=message.get("annotations") or [])

    # ── 官方图像理解（Vision）：deepseek-flash 支持 JPEG/PNG/GIF/WebP ──
    def vision(self, prompt: str, image_paths=None, image_urls=None,
               detail: str = "auto", thinking: str = "", reasoning_effort: str = "") -> str:
        """图文问答。image_paths=本地文件列表（转 base64），image_urls=公网链接。

        官方限制：单图 ≤32MiB（base64/URL）、请求体 ≤48MiB、单边 ≤8192px、
        单请求最多 600 图。返回最终回答文本（不含 reasoning_content）。
        """
        import base64
        import mimetypes
        blocks = [{"type": "text", "text": str(prompt or "")}]
        for p in (image_paths or []):
            try:
                raw = open(p, "rb").read()
                mime = mimetypes.guess_type(str(p))[0] or "image/jpeg"
                b64 = base64.b64encode(raw).decode("ascii")
                blocks.append({"type": "image_url",
                               "image_url": {"url": "data:%s;base64,%s" % (mime, b64),
                                             "detail": detail}})
            except Exception:
                continue
        for u in (image_urls or []):
            u = str(u or "").strip()
            if u:
                blocks.append({"type": "image_url",
                               "image_url": {"url": u, "detail": detail}})
        kw = {}
        if thinking in ("enabled", "disabled"):
            kw["thinking"] = thinking
        if reasoning_effort in ("low", "high", "max"):
            kw["reasoning_effort"] = reasoning_effort
        r = self.chat([{"role": "user", "content": blocks}], **kw)
        return str(getattr(r, "content", "") or "").strip()

    def complete(self, system: str, user: str, json_mode: bool = False) -> str:
        _budget_reserve(not self._is_local())
        key = self._key()
        if not key:
            raise RuntimeError("LLM API key missing: " + self.api_key_env)
        data = json.dumps(self.body(system, user, json_mode), ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            self.url, data=data,
            headers={"Content-Type": "application/json",
                     "Authorization": "Bearer " + key},
            method="POST")
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            d = json.loads(resp.read().decode("utf-8", "replace"))
        usage = dict(d.get("usage") or {})
        self.last_usage = usage
        self.total_tokens += int(usage.get("total_tokens") or (
            int(usage.get("prompt_tokens") or 0) + int(usage.get("completion_tokens") or 0)))
        self.cache_hit_tokens += int(usage.get("prompt_cache_hit_tokens") or 0)
        self.cache_miss_tokens += int(usage.get("prompt_cache_miss_tokens") or 0)
        _LLM_CACHE_STATS["calls"] += 1
        _LLM_CACHE_STATS["hit"] += int(usage.get("prompt_cache_hit_tokens") or 0)
        _LLM_CACHE_STATS["miss"] += int(usage.get("prompt_cache_miss_tokens") or 0)
        try:
            from dgtf_super_agent.src.cost_dashboard import record_usage
            record_usage(self.model, usage, not self._is_local())
        except Exception:
            pass
        return str(((d.get("choices") or [{}])[0].get("message") or {}).get("content") or "")

class WorkBuddyLLM:
    """WorkBuddy CLI 的 LLM 适配器：与 OpenAICompatibleClient 同接口。

    为什么需要：SA 的 dgtf_native.executor 用 _llm_from_ctx 直接建付费客户端，
    绕过 backend 注册表；DeepSeek 欠费时 native 层 402 全挂。本适配器让
    native 层在欠费时也能走用户自己的 WorkBuddy 额度（CLI 已登录）。

    只实现 native 层实际用到的接口：complete(system, user, json_mode) 与
    total_tokens / model / max_tokens 属性；_record_cost 会读它们但不强依赖。
    """
    def __init__(self, model: str = "hy4flash", timeout_s: float = 180.0):
        self.model = str(model or "hy4flash")
        self.timeout_s = float(timeout_s or 180.0)
        self.total_tokens = 0
        self.last_usage = {}
        self.cache_hit_tokens = 0
        self.cache_miss_tokens = 0
        self.max_tokens = 0
        self._backend = None

    def complete(self, system: str, user: str, json_mode: bool = False) -> str:
        from dgtf_engine.sa.backend_impls import WorkBuddyChatBackend
        b = self._backend or WorkBuddyChatBackend(
            model=self.model, timeout_s=self.timeout_s)
        self._backend = b
        ok, env = b.available({})
        if not ok:
            raise RuntimeError("WorkBuddyLLM unavailable: " + str(env)[:200])
        parts = [str(system or "").strip()]
        if json_mode:
            parts.append("只输出一个合法 JSON 对象，不要 markdown 围栏、不要解释文字。")
        parts.append(str(user or ""))
        sep = chr(10) * 2
        ok2, text = b._call(sep.join(x for x in parts if x))
        if not ok2:
            raise RuntimeError("WorkBuddyLLM call failed: " + str(text)[:300])
        # 粗略 token 计数（CLI 不返回 usage）；只用于 native 层的统计，不结算。
        self.total_tokens += (len(str(system or "")) + len(str(user or ""))) // 3
        return str(text or "")

