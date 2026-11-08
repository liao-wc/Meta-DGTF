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


class V2LLM:
    """V2 原生 LLM 客户端；只做 chat + usage 记账。"""

    def __init__(self, config: dict, root: Path | None = None):
        self.config = config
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

    def call(self, system: str, user: str, temperature: float = 0.6,
             max_tokens: int = 1600, json_mode: bool = False,
             stage: str | None = None, cost_stage: str | None = None,
             **kwargs):
        self.total_calls += 1
        req = {
            "model": self.model,
            "messages": [{"role": "system", "content": str(system or "")},
                         {"role": "user", "content": str(user or "")}],
            "temperature": float(temperature),
            "max_tokens": int(max_tokens or 1600),
        }
        if json_mode:
            req["response_format"] = {"type": "json_object"}
        resp = self._get_client().chat.completions.create(**req)
        content = ""
        try:
            content = str(resp.choices[0].message.content or "")
        except Exception:  # noqa: BLE001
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
        return content
