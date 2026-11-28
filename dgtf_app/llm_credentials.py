#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Single credential policy for Super Agent LLM calls.

All app/engine LLM paths should resolve the API key through this module:
Super_Agent_API_KEY -> DGTF_API_KEY -> DEEPSEEK_API_KEY -> OPENAI_API_KEY.
apply_env() mirrors the resolved key into the legacy environment names so
older clients keep working without their own key-selection logic.
"""
import hashlib
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = ROOT / ".env"
CONFIG_PATH = ROOT / "dgtf_memory" / "agent_console" / "config.json"
KEY_PRIORITY = ("Super_Agent_API_KEY", "Super-Agent_API_KEY",
                "DGTF_API_KEY", "DEEPSEEK_API_KEY", "OPENAI_API_KEY")
ALIAS_ENVS = ("Super_Agent_API_KEY", "DGTF_API_KEY",
              "DEEPSEEK_API_KEY", "OPENAI_API_KEY")
MIRROR_ENVS = ("DGTF_API_KEY", "DEEPSEEK_API_KEY", "OPENAI_API_KEY")


def _env_file_values() -> dict:
    out = {}
    try:
        for line in ENV_PATH.read_text(encoding="utf-8", errors="replace").splitlines():
            s = line.strip()
            if not s or s.startswith("#") or "=" not in s:
                continue
            k, v = s.split("=", 1)
            k = k.strip()
            v = v.strip().strip('"').strip("'")
            if k and v:
                out[k] = v
    except Exception:
        pass
    return out


def get(name: str) -> str:
    val = str(os.getenv(name) or "").strip()
    if val:
        return val
    return str(_env_file_values().get(name) or "").strip()


def resolve_key() -> tuple:
    for name in KEY_PRIORITY:
        val = get(name)
        if val:
            return val, name
    return "", ""


def api_key() -> str:
    return resolve_key()[0]


def key_source() -> str:
    return resolve_key()[1]


_LOCAL_BASES = ("http://127.0.0.1:8080/v1", "http://127.0.0.1:8081/v1",
                "http://127.0.0.1:8773/v1")


def _hybrid():
    """混合部署生效时返回 hybrid_chain；否则 None（测试/脚本 legacy）。"""
    try:
        try:
            import hybrid_chain as _hc
        except Exception:  # noqa: BLE001
            from dgtf_app import hybrid_chain as _hc
        return _hc if _hc.mode() == "hybrid" else None
    except Exception:  # noqa: BLE001
        return None


def base_url() -> str:
    hc = _hybrid()
    if hc is not None:
        try:
            from dgtf_app import local_only as _lo
            if _lo.llm_lane() == "cloud" and _lo.cloud_enabled():
                return _lo.cloud_base()
        except Exception:  # noqa: BLE001
            pass
        try:
            return hc.primary_base_url()
        except Exception:  # noqa: BLE001
            pass
    for name in ("Super_Agent_BASE_URL", "DGTF_BASE_URL",
                 "DEEPSEEK_BASE_URL"):
        val = get(name)
        if val:
            url = val.rstrip("/")
            # 部署文件清掉后，环境里可能还残留 hybrid 时写入的本地地址；
            # legacy 下跳过它，回到用户配置/云端，保证可逆。
            if url in _LOCAL_BASES:
                continue
            return url
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.is_file() else {}
        val = str(cfg.get("remote_base_url") or "").strip()
        if val:
            return val.rstrip("/")
    except Exception:
        pass
    try:
        from dgtf_app import local_only as _lo
        if _lo.enabled():
            return _lo.local_base()
    except Exception:  # noqa: BLE001
        pass
    return "https://api.deepseek.com/v1"


def model() -> str:
    hc = _hybrid()
    if hc is not None:
        try:
            from dgtf_app import local_only as _lo
            if _lo.llm_lane() == "cloud" and _lo.cloud_enabled():
                return _lo.cloud_model()
        except Exception:  # noqa: BLE001
            pass
        try:
            u = str(hc.select().get("upstream") or "legacy")
            return "qwen3.6-35b-a3b" if u == "llama" else "local"
        except Exception:  # noqa: BLE001
            pass
    for name in ("Super_Agent_MODEL", "DGTF_MODEL", "DEEPSEEK_MODEL"):
        val = get(name)
        if val:
            return val
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.is_file() else {}
        val = str(cfg.get("remote_model") or "").strip()
        if val:
            return val
    except Exception:
        pass
    return "deepseek-chat"


def apply_env() -> dict:
    """Mirror the Super-Agent key into legacy env names; return public meta."""
    key, source = resolve_key()
    if key:
        os.environ["Super_Agent_API_KEY"] = key
        for name in MIRROR_ENVS:
            os.environ[name] = key
        os.environ["DGTF_LLM_KEY_SOURCE"] = source
    base = base_url()
    mod = model()
    # ★ 混合部署时把本地端点写进 legacy env，让仍直接读 DGTF_BASE_URL 的
    #   SA/native 组件也走本地；legacy 下写回原解析值（正常情况下同值）。
    if base:
        os.environ["DGTF_BASE_URL"] = base
        os.environ["Super_Agent_BASE_URL"] = base
    if mod:
        os.environ["DGTF_MODEL"] = mod
        os.environ["Super_Agent_MODEL"] = mod
    return {"key_available": bool(key), "key_source": source,
            "base_url": base, "model": mod}


def public_status() -> dict:
    apply_env()
    key = api_key()
    source = (os.getenv("DGTF_LLM_KEY_SOURCE") or key_source())
    digest = hashlib.sha256(key.encode("utf-8")).hexdigest()[:10] if key else ""
    aliases_set = bool(key) and all(
        os.getenv(name) == key for name in MIRROR_ENVS)
    try:
        cfg = json.loads(CONFIG_PATH.read_text(encoding="utf-8")) if CONFIG_PATH.is_file() else {}
    except Exception:
        cfg = {}
    return {
        "ok": True,
        "policy": "super_agent_key_only",
        "key_available": bool(key),
        "key_source": source,
        "key_env": source,
        "key_fingerprint": digest,
        "key_masked": ("***" + key[-4:]) if key else "",
        "base_url": base_url(),
        "model": model(),
        "remote_api_enabled": bool(cfg.get("remote_api_enabled")),
        "remote_key_env": str(cfg.get("remote_key_env") or ""),
        "env_aliases": list(MIRROR_ENVS),
        "env_aliases_set": bool(aliases_set),
        "priority": list(KEY_PRIORITY),
        "services": {
            "unified_router": "Super_Agent_API_KEY",
            "v2main": "Super_Agent_API_KEY",
            "dgtf_engine": "Super_Agent_API_KEY",
            "super_agent_route_kernel": "Super_Agent_API_KEY",
            "autonomous_runner": "Super_Agent_API_KEY",
            "dual_review_primary": "Super_Agent_API_KEY",
        },
        "non_llm_exceptions": {
            "tavily": "TAVILY_API_KEY",
            "qwen_reviewer": "QWEN_API_KEY",
        },
        "config": {"remote_base_url": str(cfg.get("remote_base_url") or ""),
                   "remote_model": str(cfg.get("remote_model") or "")},
    }
