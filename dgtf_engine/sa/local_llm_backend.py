# -*- coding: utf-8 -*-
"""SA 本地 35B 后端：直连 8080 llama-server（qwen3.6-35b-a3b）。

与 SA `local`（旧 8773 QA 校验器）和 `local_hybrid`（8081 Forge 护栏代理）
不同，本后端直接复用 DGTF 引擎已验证的本地 8080 端点和上下文预算：
- 可用性：复用 local_prompt_budget.probe_server_ctx()（300s 缓存，/props 读 n_ctx）；
- 提示词上限与 max_tokens：复用 char_budget()，不自己造第二套预算口径；
- 只做 chat，不声明 tools 能力（动手任务仍走 actions/engine/mission/dsh）。
"""
from __future__ import annotations

import os

from dgtf_engine.dgtf_v2.local_prompt_budget import (
    char_budget,
    probe_server_ctx,
)
from dgtf_engine.sa.backend_dispatch import (
    BackendPort,
    BackendResult,
    COST_LOCAL,
    KIND_CHAT,
    _flag_off,
)

DEFAULT_BASE = "http://127.0.0.1:8080/v1"
DEFAULT_MODEL = "qwen3.6-35b-a3b"


def _base_url(ctx: dict = None) -> str:
    c = dict(ctx or {})
    return str(c.get("llm_base_url")
               or os.getenv("DGTF_SA_LOCAL_LLM_URL")
               or DEFAULT_BASE).strip().rstrip("/")


def _model(ctx: dict = None) -> str:
    c = dict(ctx or {})
    return str(c.get("llm_model")
               or os.getenv("DGTF_SA_LOCAL_LLM_MODEL")
               or DEFAULT_MODEL).strip()


def _timeout() -> float:
    try:
        return max(10.0, min(240.0,
                             float(os.getenv("DGTF_SA_LOCAL_LLM_TIMEOUT", "90") or 90)))
    except (TypeError, ValueError):
        return 90.0


class LocalLLMBackend(BackendPort):
    """本地 8080 qwen3.6-35b-a3b 直连 chat 后端。"""

    name = "local_llm"
    kind = KIND_CHAT
    capabilities = ("chat",)
    cost = COST_LOCAL
    quality = 4

    def available(self, ctx):
        c = dict(ctx or {})
        if _flag_off(c.get("allow_local_llm")):
            return False, "调用方禁用本地 8080 LLM"
        base = _base_url(c)
        n = probe_server_ctx(base)
        if not n:
            return False, "本地 8080 LLM 未就绪（/props 无响应）"
        return True, ""

    def run(self, task, ctx=None, emit=None):
        from dgtf_engine.sa.llm import OpenAICompatibleClient
        c = dict(ctx or {})
        base = _base_url(c)
        model = _model(c)
        n_ctx = probe_server_ctx(base) or 8192
        # 与引擎同口径：3072 token 预留给 chat 模板与输出，3 tokens/中文字符。
        cap = char_budget(ctx=n_ctx, reserve=3072)
        hist = c.get("history")
        msgs = []
        used = 0
        if isinstance(hist, list):
            for h in list(hist)[-12:]:
                if not isinstance(h, dict):
                    continue
                role = str(h.get("role") or "")
                if role not in ("user", "assistant"):
                    continue
                ct = str(h.get("content") or "").strip()
                if not ct:
                    continue
                take = min(len(ct), 600, max(0, cap - used - 200))
                if take <= 0:
                    break
                msgs.append({"role": role, "content": ct[:take]})
                used += take
        msgs.append({"role": "user", "content": str(task or "").strip()[:max(200, cap - used)]})
        max_tokens = max(512, min(2048, int(n_ctx) - 4096))
        try:
            llm = OpenAICompatibleClient(
                base_url=base, model=model,
                api_key_env="DGTF_LOCAL_KEY", timeout=_timeout())
            res = llm.chat(msgs, temperature=0.3, max_tokens=max_tokens)
            ans = str(getattr(res, "content", "") or "").strip()
            return BackendResult(bool(ans), answer=ans, progress=bool(ans),
                                 note="本地 8080（%s）" % model)
        except Exception as exc:  # noqa: BLE001
            return BackendResult(
                False, note="本地 8080 失败：%s" % str(exc)[:160])
