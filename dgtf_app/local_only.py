# -*- coding: utf-8 -*-
"""三车道混合策略：本地 / 外部工具 / 云 API 都可参与，默认本地优先。

规则（从高到低）：
  1. DGTF_LOCAL_ONLY=1          ⇒ 纯本地硬门（云/外部禁用）
  2. DGTF_ALLOW_CLOUD=1         ⇒ 显式允许云（人工放行）
  3. DGTF_DISABLE_CLOUD=1       ⇒ 禁用云，但外部工具仍可用
  4. deployment cloud_enabled / external_enabled / local_only 字段
  5. 默认：hybrid 三车道全开，本地优先；legacy 不改变行为

说明：上一个版本把 hybrid 默认当成 local-only；按用户最新要求改为
“本地 + 外部 + 云 API 混合”，local-only 变成显式模式，而不是默认。
"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOCAL_BASE = "http://127.0.0.1:8080/v1"
FAST_BASE = "http://127.0.0.1:8081/v1"


def _flag(raw) -> bool:
    return str(raw).strip().lower() not in ("", "0", "false", "off", "no")


def _dep() -> dict:
    try:
        from dgtf_app import hybrid_chain as hc
        return hc.deployment() or {}
    except Exception:  # noqa: BLE001
        try:
            import hybrid_chain as hc  # type: ignore
            return hc.deployment() or {}
        except Exception:  # noqa: BLE001
            return {}


def local_only() -> bool:
    """纯本地硬门：只有显式 local_only 才禁用云/外部。"""
    if _flag(os.getenv("DGTF_ALLOW_CLOUD", "0")):
        return False
    if _flag(os.getenv("DGTF_LOCAL_ONLY", "0")):
        return True
    if _flag(_dep().get("local_only", "0")):
        return True
    return False


def enabled() -> bool:
    """向后兼容：旧调用方把 enabled 当纯本地硬门。"""
    return local_only()


def cloud_enabled() -> bool:
    if local_only():
        return False
    if _flag(os.getenv("DGTF_ALLOW_CLOUD", "0")):
        return True
    if _flag(os.getenv("DGTF_DISABLE_CLOUD", "0")):
        return False
    d = _dep()
    if "cloud_enabled" in d:
        return _flag(d.get("cloud_enabled"))
    return True


def external_enabled() -> bool:
    """外部工具（WorkBuddy/DSH/网页）车道。"""
    if local_only():
        return False
    if _flag(os.getenv("DGTF_DISABLE_EXTERNAL", "0")):
        return False
    d = _dep()
    if "external_enabled" in d:
        return _flag(d.get("external_enabled"))
    return True


def is_local_url(url: str) -> bool:
    u = str(url or "").strip().lower()
    return u.startswith(("http://127.0.0.1", "http://localhost",
                         "https://127.0.0.1", "https://localhost"))


def guard_url(url: str) -> str:
    """仅 local_only 时把云 URL 换成本地主推理；三车道模式原样返回。"""
    if not local_only() or is_local_url(url):
        return url
    return LOCAL_BASE


def local_base(task: str = "") -> str:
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


def cloud_base() -> str:
    """云 API base（配置里的 remote_base_url）；local-only 下返回本地。"""
    if not cloud_enabled():
        return local_base()
    try:
        cfg_path = ROOT / "dgtf_memory" / "agent_console" / "config.json"
        import json
        cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
        url = str(cfg.get("remote_base_url") or "").strip()
        if url:
            return url.rstrip("/")
    except Exception:  # noqa: BLE001
        pass
    return "https://api.deepseek.com/v1"


def cloud_model() -> str:
    try:
        cfg_path = ROOT / "dgtf_memory" / "agent_console" / "config.json"
        import json
        cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.is_file() else {}
        return str(cfg.get("remote_model") or "deepseek-chat")
    except Exception:  # noqa: BLE001
        return "deepseek-chat"


def llm_lane() -> str:
    """local（默认本地优先）| cloud（显式云 API）| auto。"""
    v = str(os.getenv("DGTF_LLM_LANE") or "").strip().lower()
    if v in ("local", "cloud", "auto"):
        return v
    d = _dep()
    v = str(d.get("llm_lane") or "").strip().lower()
    return v if v in ("local", "cloud", "auto") else "local"


def status() -> dict:
    try:
        from dgtf_app import hybrid_chain as hc
        mode = hc.mode()
    except Exception:  # noqa: BLE001
        mode = ""
    return {"local_only": local_only(), "cloud_enabled": cloud_enabled(),
            "external_enabled": external_enabled(),
            "llm_lane": llm_lane(), "hybrid_mode": mode,
            "local_base": LOCAL_BASE, "fast_base": FAST_BASE,
            "cloud_base": cloud_base()}
