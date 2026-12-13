# -*- coding: utf-8 -*-
"""DGTF runtime · OpenAI 兼容适配器（标准库实现，可选依赖）。

存在意义：让 runtime 只说“给我一个 llm(system, user, **kw) -> str”，
不把 openai SDK / 本地模型 / App 拖进 engine-only 包。

安全：密钥只进请求头，不进日志、不进异常文本。
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Callable

DEFAULT_BASE = "https://api.openai.com/v1"
__all__ = ["make_llm", "LLMError", "redact"]


class LLMError(RuntimeError):
    """适配器层失败；消息里保证不含密钥。"""


def redact(text: str, secret: str) -> str:
    """把密钥从任意文本里抹掉；空密钥原样返回。"""
    text = str(text)
    if secret:
        text = text.replace(str(secret), "***")
    return text


def make_llm(model: str, *, base_url: str = DEFAULT_BASE,
             api_key: str = "", timeout: float = 60.0,
             extra_headers: dict[str, str] | None = None
             ) -> Callable[..., str]:
    """返回一个 OpenAI 兼容的 chat.completions 调用函数。

    参数
    ----
    model      : 模型名，如 "deepseek-chat" / "qwen3.6-35b-a3b"
    base_url   : 兼容端点，末尾可带或不带 /v1
    api_key    : 只写入 Authorization 头；不会出现在异常/日志里
    timeout    : 秒
    extra_headers : 额外请求头（如自定义路由）

    返回
    ----
    llm(system, user, temperature=0.6, max_tokens=1024) -> str
    """
    root = str(base_url or DEFAULT_BASE).rstrip("/")
    url = root + "/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    if api_key:
        headers["Authorization"] = "Bearer " + str(api_key)
    if extra_headers:
        headers.update({str(k): str(v) for k, v in extra_headers.items()})

    def llm(system: str, user: str, temperature: float = 0.6,
            max_tokens: int = 1024, **kwargs: Any) -> str:
        payload = {
            "model": str(model),
            "messages": [
                {"role": "system", "content": str(system)},
                {"role": "user", "content": str(user)},
            ],
            "temperature": float(temperature),
            "max_tokens": int(max_tokens),
        }
        if kwargs.get("json_mode"):
            payload["response_format"] = {"type": "json_object"}
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers,
                                     method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read().decode("utf-8", errors="replace")
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")[:500]
            raise LLMError(redact("HTTP %s: %s" % (exc.code, detail),
                                  str(api_key))) from None
        except Exception as exc:  # noqa: BLE001
            raise LLMError(redact("%s: %s" % (type(exc).__name__, exc),
                                  str(api_key))) from None
        try:
            obj = json.loads(body)
            return str(obj["choices"][0]["message"]["content"])
        except Exception as exc:  # noqa: BLE001
            raise LLMError(redact("bad response: %r (%s)"
                                  % (body[:200], exc), str(api_key))) from None

    return llm
