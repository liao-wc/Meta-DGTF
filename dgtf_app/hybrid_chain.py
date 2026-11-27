# -*- coding: utf-8 -*-
"""混合本地链路 · 可切换层（2026-11-27）

在既有 `local_chain.py`（legacy：引擎 → 8773 shim → 8772 推理）之上叠加一条
**混合链路**，把「链接任务」里的架构成分真正接进来：

    legacy  App/引擎 → 8773(shim) → 8772(torch 推理)          [默认，判据不动]
    hybrid  App/引擎 → 8081(Forge 护栏代理) → 8773(shim) → 8772(推理)
                                    │
                                    └─ LodeDB(cuda 嵌入) 作为 RAG 检索层
                                       microAgents 作为编排层（可选）

设计红线（与项目约定一致）：
  1. **默认 legacy**。`DGTF_LOCAL_CHAIN` 未设置或为 legacy 时，本模块不改变任何行为。
  2. **不改 `local_chain.LOCAL_PRESET_OVERRIDES`**——那是 `test_local_chain S5` 锁定
     的生成源。hybrid 的预设覆盖由本模块单独产出。
  3. **不写历史、不写 outputs/、不改判据语义**；只读健康快照 + 生成隔离的预设文本。
  4. Forge / LodeDB 缺包或不可用时，health 明确报 `available=False`，不静默降级。

开关：
  DGTF_LOCAL_CHAIN        legacy(默认) | hybrid
  DGTF_HYBRID_FORGE_URL   默认 http://127.0.0.1:8081/v1
  DGTF_HYBRID_SHIM_URL    默认 http://127.0.0.1:8773/v1
  DGTF_HYBRID_LODEDb_PATH 默认 dgtf_memory/hybrid_knowledge

用法：
    from dgtf_app import hybrid_chain
    hybrid_chain.mode()            # 'legacy' | 'hybrid'
    hybrid_chain.health_snapshot() # 四通道读数
    hybrid_chain.preset_overrides()# hybrid 模式的 api.* 覆盖（不写入生产配置）
"""
from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FORGE = "http://127.0.0.1:8081/v1"
DEFAULT_SHIM = "http://127.0.0.1:8773/v1"
DEFAULT_LLAMA = "http://127.0.0.1:8080/v1"
DEFAULT_KB = "dgtf_memory/hybrid_knowledge"


def mode() -> str:
    v = str(os.getenv("DGTF_LOCAL_CHAIN", "legacy")).strip().lower()
    return v if v in ("legacy", "hybrid") else "legacy"


def forge_url() -> str:
    return os.getenv("DGTF_HYBRID_FORGE_URL", DEFAULT_FORGE).rstrip("/")


def shim_url() -> str:
    return os.getenv("DGTF_HYBRID_SHIM_URL", DEFAULT_SHIM).rstrip("/")


def kb_path() -> Path:
    p = Path(os.getenv("DGTF_HYBRID_LODEDb_PATH", DEFAULT_KB))
    return p if p.is_absolute() else ROOT / p


def llama_url() -> str:
    """llama-server 地址（Qwen3.6-35B-A3B + MoE offload）。

    DGTF_HYBRID_UPSTREAM=llama 时，hybrid 的主推理走它；否则仍走 8773 shim。
    默认 legacy：不改变现有链路。
    """
    return os.getenv("DGTF_HYBRID_LLAMA_URL", DEFAULT_LLAMA).rstrip("/")


def upstream() -> str:
    """当前 hybrid 的主推理上游：llama | legacy。"""
    v = str(os.getenv("DGTF_HYBRID_UPSTREAM", "legacy")).strip().lower()
    return v if v in ("llama", "legacy") else "legacy"


def primary_base_url() -> str:
    """hybrid 模式下 App/引擎应该连的 base_url。"""
    if upstream() == "llama":
        return llama_url()
    return forge_url()


def _probe(url: str, timeout: float = 2.0) -> dict:
    t0 = time.time()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            body = r.read(4096).decode("utf-8", "replace")
        return {"ok": True, "ms": round((time.time() - t0) * 1000, 1),
                "body": body[:300]}
    except Exception as e:
        return {"ok": False, "ms": round((time.time() - t0) * 1000, 1),
                "error": f"{type(e).__name__}: {str(e)[:120]}"}


def _pkg_available(name: str) -> dict:
    import importlib
    try:
        m = importlib.import_module(name)
        return {"available": True, "version": getattr(m, "__version__", "?")}
    except Exception as e:
        return {"available": False, "error": f"{type(e).__name__}: {str(e)[:100]}"}


def _lodedb_reading() -> dict:
    """只读：确认嵌入设备是 cuda，绝不静默接受 cpu。"""
    try:
        from lodedb import LodeDB
        db = LodeDB(str(kb_path()), model="minilm")
        dev = db.embedding_resolution.effective_device
        return {"available": True, "effective_device": dev,
                "gpu_ok": dev == "cuda",
                "fallback_reason": db.embedding_resolution.fallback_reason}
    except Exception as e:
        return {"available": False, "error": f"{type(e).__name__}: {str(e)[:160]}"}


def health_snapshot() -> dict:
    """四通道健康读数。legacy 模式也返回完整结构，方便 App 侧统一展示。"""
    return {
        "mode": mode(),
        "forge": {
            **_probe(forge_url().replace("/v1", "/v1/models")),
            **_pkg_available("forge"),
        },
        "orchestration": _pkg_available("microAgents"),
        "retrieval": _lodedb_reading(),
        "shim": _probe(shim_url().replace("/v1", "/v1/models")),
        # llama-server（Qwen3.6-35B-A3B）—— 端口 8080，OpenAI 兼容
        "llama": _probe(llama_url().replace("/v1", "/v1/models"), timeout=3.0),
        "upstream": upstream(),
        "paths": {"forge": forge_url(), "shim": shim_url(),
                  "llama": llama_url(), "kb": str(kb_path())},
    }


def hybrid_ready() -> bool:
    """hybrid 真正可用的硬条件：Forge 通 + 嵌入在 GPU 上。"""
    h = health_snapshot()
    return bool(h["forge"]["ok"] and h["retrieval"].get("gpu_ok"))


def preset_overrides() -> dict:
    """hybrid 模式的 api.* 覆盖；调用方自己决定是否 apply，不写生产配置。"""
    if mode() != "hybrid":
        return {}
    return {
        "api.base_url": primary_base_url(),
        "api.key": "local-shim",
        "api.default_model": "local" if upstream() == "legacy" else "qwen3.6-35b-a3b",
        "api.reasoner_model": "local" if upstream() == "legacy" else "qwen3.6-35b-a3b",
        "api.timeout": 240,
        "web_search.enabled": False,
    }


if __name__ == "__main__":
    print(json.dumps(health_snapshot(), ensure_ascii=False, indent=2))
