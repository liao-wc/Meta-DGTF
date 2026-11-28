# -*- coding: utf-8 -*-
"""纯本地硬门：hybrid 部署默认禁止云 API 回退。

规则（从高到低）：
  1. DGTF_ALLOW_CLOUD=1  ⇒ 允许云（显式人工放行）
  2. DGTF_LOCAL_ONLY=1   ⇒ 强制本地
  3. hybrid_chain.mode()==hybrid ⇒ 默认本地（App 部署文件生效时）
  4. 其余 legacy ⇒ 不改变行为

用途：
  - backend_router 不再把深链路/fast 档回退 cloud
  - SA backend registry 不注册 remote/dsh/deepseek_web/workbuddy 云后端
  - llm_credentials / SA llm 的兜底 URL 不再落 api.deepseek.com
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CLOUD_HOSTS = ("api.deepseek.com", "deepseek.com", "openai.com",
               "api.openai.com", "workbuddy.link")
LOCAL_BASE = "http://127.0.0.1:8080/v1"
FAST_BASE = "http://127.0.0.1:8081/v1"


def _flag(raw) -> bool:
    return str(raw).strip().lower() not in ("", "0", "false", "off", "no")


def enabled() -> bool:
    if _flag(os.getenv("DGTF_ALLOW_CLOUD", "0")):
        return False
    if _flag(os.getenv("DGTF_LOCAL_ONLY", "0")):
        return True
    try:
        from dgtf_app import hybrid_chain as hc
    except Exception:  # noqa: BLE001
        try:
            import hybrid_chain as hc  # type: ignore
        except Exception:  # noqa: BLE001
            return False
    try:
        return hc.mode() == "hybrid"
    except Exception:  # noqa: BLE001
        return False


def is_local_url(url: str) -> bool:
    u = str(url or "").strip().lower()
    return u.startswith(("http://127.0.0.1", "http://localhost",
                         "https://127.0.0.1", "https://localhost"))


def guard_url(url: str) -> str:
    """local-only 时把云 URL 换成本地主推理；本地 URL 原样返回。"""
    if not enabled() or is_local_url(url):
        return url
    return LOCAL_BASE


def local_base(task: str = "") -> str:
    """按任务复杂度给本地 base（简单→4B，复杂/空→35B）。"""
    try:
        from dgtf_app import hybrid_chain as hc
        return str(hc.primary_base_url(task=task or None) or LOCAL_BASE)
    except Exception:  # noqa: BLE001
        return LOCAL_BASE


def local_model(task: str = "") -> str:
    try:
        from dgtf_app import hybrid_chain as hc
        ov = hc.preset_overrides(task=task or None) or {}
        return str(ov.get("api.default_model") or "qwen3.6-35b-a3b")
    except Exception:  # noqa: BLE001
        return "qwen3.6-35b-a3b"


def status() -> dict:
    try:
        from dgtf_app import hybrid_chain as hc
        mode = hc.mode()
    except Exception:  # noqa: BLE001
        mode = ""
    return {"local_only": enabled(),
            "allow_cloud": _flag(os.getenv("DGTF_ALLOW_CLOUD", "0")),
            "hybrid_mode": mode,
            "local_base": LOCAL_BASE, "fast_base": FAST_BASE}
