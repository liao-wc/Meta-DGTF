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
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_FORGE = "http://127.0.0.1:8081/v1"
DEFAULT_SHIM = "http://127.0.0.1:8773/v1"
DEFAULT_LLAMA = "http://127.0.0.1:8080/v1"
DEFAULT_OLLAMA = "http://127.0.0.1:11434/v1"
DEFAULT_KB = "dgtf_memory/hybrid_knowledge"


MODE_FILE = ROOT / "dgtf_memory" / "hybrid_chain_mode.json"


def mode_file() -> Path:
    raw = (os.getenv("DGTF_HYBRID_MODE_FILE")
           or os.getenv("DGTF_WORKBUDDY_MODE_FILE"))
    return Path(raw or str(MODE_FILE))


def _flag(raw) -> bool:
    return str(raw).strip().lower() not in ("0", "false", "off", "no", "")


def _app_process() -> bool:
    """只让 App 进程（server.py）读部署模式文件。

    这样测试/脚本仍默认 legacy（chat parity 逐字不变），而运行中的 App 可以
    在**不重启**的情况下切 hybrid —— 模式文件是部署控制面，不是全局默认。
    """
    if _flag(os.getenv("DGTF_HYBRID_DEPLOY",
                       os.getenv("DGTF_WORKBUDDY_DEPLOY", "0"))):
        return True
    argv = " ".join(sys.argv).replace("\\", "/").lower()
    return "dgtf_app/server.py" in argv


def deployment() -> dict:
    """读部署模式文件；不存在/坏掉一律空，不抛。"""
    try:
        p = mode_file()
        if not p.is_file():
            return {}
        raw = json.loads(p.read_text(encoding="utf-8", errors="replace") or "{}")
        if not isinstance(raw, dict):
            return {}
        out = {}
        m = str(raw.get("mode") or "").strip().lower()
        if m in ("legacy", "hybrid"):
            out["mode"] = m
        u = str(raw.get("upstream") or "").strip().lower()
        if u in ("legacy", "llama", "forge", "shim"):
            out["upstream"] = u
        pcy = str(raw.get("policy") or "").strip().lower()
        if pcy in ("quality", "latency", "balanced"):
            out["policy"] = pcy
        out["auto"] = _flag(raw.get("auto", "0"))
        out["global_overlay"] = _flag(raw.get("global_overlay", "0"))
        for _k in ("cloud_enabled", "external_enabled", "local_only"):
            if _k in raw:
                out[_k] = _flag(raw.get(_k))
        _lane = str(raw.get("llm_lane") or "").strip().lower()
        if _lane in ("local", "cloud", "auto"):
            out["llm_lane"] = _lane
        out["updated_at"] = raw.get("updated_at")
        return out
    except Exception:
        return {}


def deployed() -> dict:
    """当前进程真正生效的部署覆盖（只有 App 进程读文件）。"""
    return deployment() if _app_process() else {}


def set_deploy(mode: str = "hybrid", auto: bool = True,
               policy: str = "balanced", upstream: str = "legacy",
               global_overlay: bool = True, note: str = "",
               cloud_enabled: bool = True, external_enabled: bool = True,
               local_only: bool = False, llm_lane: str = "local") -> dict:
    """写部署模式文件（原子替换）；下一条 App 请求即生效，无需重启。"""
    m = str(mode or "legacy").strip().lower()
    if m not in ("legacy", "hybrid"):
        raise ValueError("mode must be legacy|hybrid")
    u = str(upstream or "legacy").strip().lower()
    if u not in ("legacy", "llama", "forge", "shim"):
        raise ValueError("upstream must be legacy|llama|forge|shim")
    pc = str(policy or "balanced").strip().lower()
    if pc not in ("quality", "latency", "balanced"):
        raise ValueError("policy must be quality|latency|balanced")
    _lane = str(llm_lane or "local").strip().lower()
    if _lane not in ("local", "cloud", "auto"):
        raise ValueError("llm_lane must be local|cloud|auto")
    state = {"schema": "hybrid_chain_mode_v1", "mode": m,
             "auto": bool(auto), "policy": pc, "upstream": u,
             "global_overlay": bool(global_overlay),
             "cloud_enabled": bool(cloud_enabled),
             "external_enabled": bool(external_enabled),
             "local_only": bool(local_only),
             "llm_lane": _lane,
             "note": str(note or ""), "updated_at": time.time(),
             "updated_iso": time.strftime("%Y-%m-%dT%H:%M:%S")}
    p = mode_file()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(state, ensure_ascii=False, indent=1) + "\n",
                   encoding="utf-8")
    tmp.replace(p)
    reset_selection_cache()
    return state


def clear_deploy() -> bool:
    """删除部署文件 ⇒ 回到 legacy（App 下一条请求生效）。"""
    try:
        p = mode_file()
        if p.is_file():
            p.unlink()
        reset_selection_cache()
        return True
    except Exception:
        return False


def mode() -> str:
    env = os.getenv("DGTF_LOCAL_CHAIN")
    if env is not None:
        v = str(env).strip().lower()
        return v if v in ("legacy", "hybrid") else "legacy"
    d = deployed()
    v = str(d.get("mode") or "legacy").strip().lower()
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


def ollama_url() -> str:
    """快通道 Ollama（Qwen3-4B instruct-cpu）地址。"""
    return os.getenv("DGTF_HYBRID_OLLAMA_URL", DEFAULT_OLLAMA).rstrip("/")


def upstream() -> str:
    """当前 hybrid 的主推理上游：llama | legacy（部署文件还可 forge|shim）。"""
    env = os.getenv("DGTF_HYBRID_UPSTREAM")
    if env is not None:
        v = str(env).strip().lower()
        return v if v in ("llama", "legacy") else "legacy"
    v = str(deployed().get("upstream") or "legacy").strip().lower()
    return v if v in ("legacy", "llama", "forge", "shim") else "legacy"


TUNING_FILE = ROOT / "dgtf_memory" / "hybrid_chain_tuning.json"
PROBE_TTL = 15.0
_SEL_CACHE: dict = {"t": 0.0, "val": None}
_PROBE_CACHE: dict = {"t": 0.0, "vals": {}}
_COMPLEX_CUES = ("为什么", "分析", "比较", "设计", "推理", "证明", "架构",
                 "方案", "多步", "代码", "实现", "调试", "优化", "权衡",
                 "评估", "综述", "系统", "链路", "动态", "调优", "重构",
                 "解释", "规划", "证据", "对比", "判断", "是否正确",
                 "计算", "求解", "多少", "等于")
_MATH_RE = re.compile(r"\d\s*[+\-*/=×÷]\s*\d|等于|计算|多少|几[？?]?$")


def auto_enabled() -> bool:
    """auto=1 时按健康/时延动态选上游；默认关（显式 upstream）。"""
    env = os.getenv("DGTF_HYBRID_AUTO")
    if env is not None:
        return _flag(env)
    return bool(deployed().get("auto"))


def policy() -> str:
    env = os.getenv("DGTF_HYBRID_POLICY")
    if env is not None and str(env).strip():
        v = str(env).strip().lower()
        return v if v in ("quality", "latency", "balanced") else "quality"
    v = str(deployed().get("policy") or "quality").strip().lower()
    return v if v in ("quality", "latency", "balanced") else "quality"


def _probe_models(base: str, timeout: float = 1.5) -> dict:
    """只读探测 OpenAI 兼容 /v1/models，同时量时延。"""
    url = base.rstrip("/") + "/models"
    t0 = time.time()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            body = r.read(8192).decode("utf-8", "replace")
        data = json.loads(body or "{}")
        ids = [str(x.get("id")) for x in (data.get("data") or [])
               if isinstance(x, dict)]
        return {"ok": True, "ms": round((time.time() - t0) * 1000, 1),
                "models": ids, "url": url}
    except Exception as e:
        return {"ok": False, "ms": round((time.time() - t0) * 1000, 1),
                "error": f"{type(e).__name__}: {str(e)[:120]}", "url": url}


def _persist(plan: dict) -> None:
    try:
        TUNING_FILE.parent.mkdir(parents=True, exist_ok=True)
        tmp = TUNING_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n",
                       encoding="utf-8")
        tmp.replace(TUNING_FILE)
    except Exception:
        pass


def _selection_key() -> tuple:
    return (mode(), auto_enabled(), upstream(), policy())


def reset_selection_cache() -> None:
    _SEL_CACHE["t"] = 0.0
    _SEL_CACHE["val"] = None
    _SEL_CACHE.pop("key", None)
    _PROBE_CACHE["t"] = 0.0
    _PROBE_CACHE["vals"] = {}


def _probe_cached(base: str, timeout: float = 1.5) -> dict:
    now = time.time()
    if now - float(_PROBE_CACHE["t"] or 0) > PROBE_TTL:
        _PROBE_CACHE["vals"] = {}
        _PROBE_CACHE["t"] = now
    vals = _PROBE_CACHE["vals"]
    if base not in vals:
        vals[base] = _probe_models(base, timeout)
    return dict(vals[base])


def complexity(task: str) -> float:
    """任务复杂度代理（0..1）：短问题走快通道，长/多步/推理题走 35B。"""
    t = str(task or "").strip()
    if not t:
        return 0.0
    score = min(1.0, len(t) / 240.0)
    score += 0.08 * sum(1 for c in _COMPLEX_CUES if c in t)
    # 4B 快通道已替换 0.5B：简单算术/短事实不再强制升级到 35B；
    # 只有长题干（多步数学/代码/证明）才轻微加权。
    if _MATH_RE.search(t) and len(t) > 80:
        score += 0.10
    if t.count("?") + t.count("？") >= 2:
        score += 0.1
    if "\n" in t:
        score += 0.1
    return round(min(1.0, score), 3)


def select(force: bool = False, task: str | None = None) -> dict:
    """hybrid 主推理上游选择。

    auto=0（默认）⇒ 严格按 DGTF_HYBRID_UPSTREAM，零探测、零行为变化。
    auto=1 ⇒ 探 llama(8080) / forge(8081) / shim(8773)，按 policy 选一个；
              全部不可用则退回显式上游并在 reason 里写明，不假成功。
    """
    now = time.time()
    key = _selection_key()
    use_cache = task is None
    if (use_cache and not force and _SEL_CACHE["val"] is not None
            and _SEL_CACHE.get("key") == key
            and now - float(_SEL_CACHE["t"] or 0) < PROBE_TTL):
        return dict(_SEL_CACHE["val"])
    explicit = upstream()
    if not auto_enabled():
        base = {"llama": llama_url(), "shim": shim_url(),
                "forge": forge_url()}.get(explicit, forge_url())
        out = {"auto": False, "policy": policy(), "upstream": explicit,
               "base_url": base,
               "reason": "explicit", "candidates": {}, "at": now}
        if use_cache:
            _SEL_CACHE.update({"t": now, "val": out, "key": key})
        return dict(out)

    cands = {
        "llama": {**_probe_cached(llama_url()), "quality": 3,
                  "base_url": llama_url()},
        "forge": {**_probe_cached(forge_url()), "quality": 2,
                  "base_url": forge_url()},
        "shim": {**_probe_cached(shim_url(), timeout=0.2), "quality": 1,
                 "base_url": shim_url()},
    }
    try:
        budget = float(os.getenv("DGTF_HYBRID_MAX_MS", "2500") or 2500)
    except Exception:
        budget = 2500.0
    healthy = {k: v for k, v in cands.items()
               if v.get("ok") and float(v.get("ms") or 0) <= budget}
    p = policy()
    if healthy:
        if p == "latency":
            name = min(healthy, key=lambda k: healthy[k]["ms"])
        elif p == "balanced" and task:
            c = complexity(task)
            if c >= 0.45:
                # 复杂任务：35B 优先，其次按能力档
                name = max(healthy, key=lambda k: (healthy[k]["quality"],
                                                   -healthy[k]["ms"]))
            else:
                # 简单任务：0.5B 快通道，取最低时延
                fast = {k: v for k, v in healthy.items()
                        if v["quality"] <= 2} or healthy
                name = min(fast, key=lambda k: fast[k]["ms"])
        elif p == "balanced":
            name = max(healthy, key=lambda k: (healthy[k]["quality"],
                                               -healthy[k]["ms"]))
        else:  # quality：先看能力档，再看时延
            name = max(healthy, key=lambda k: (healthy[k]["quality"],
                                               -healthy[k]["ms"]))
        out = {"auto": True, "policy": p, "upstream": name,
               "base_url": healthy[name]["base_url"],
               "reason": "auto:" + p, "candidates": cands, "at": now}
        if task:
            out["task_len"] = len(str(task))
            out["task_complexity"] = complexity(task)
    else:
        base = {"llama": llama_url(), "shim": shim_url(),
                "forge": forge_url()}.get(explicit, forge_url())
        out = {"auto": True, "policy": p, "upstream": explicit,
               "base_url": base,
               "reason": "no_healthy_candidate", "candidates": cands,
               "at": now}
    if use_cache:
        _SEL_CACHE.update({"t": now, "val": out, "key": key})
        _persist(out)
    return dict(out)


def tune() -> dict:
    """强制重选一次并落盘；给兼容/调优层与 API 用。"""
    sel = select(force=True)
    sel["schema"] = "hybrid_chain_tuning_v1"
    _persist(sel)
    return sel


def primary_base_url(task: str | None = None) -> str:
    """hybrid 模式下 App/引擎应该连的 base_url。"""
    if mode() != "hybrid":
        return forge_url()
    if auto_enabled():
        return str(select(task=task).get("base_url") or forge_url())
    u = upstream()
    if u == "llama":
        return llama_url()
    if u == "shim":
        return shim_url()
    return forge_url()


def engine_overrides(explicit: dict | None = None,
                     task: str | None = None) -> dict:
    """引擎任务覆盖：显式用户覆盖优先，hybrid 缺省项补在下面。

    legacy 模式原样返回 explicit（默认 {}），保证零行为差。
    task 传入时按复杂度选上游（简单→快通道，复杂→35B）。
    """
    out = dict(explicit or {})
    if mode() != "hybrid":
        return out
    for k, v in preset_overrides(task=task).items():
        out.setdefault(k, v)
    return out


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


def retrieval_url() -> str:
    """LodeDB sidecar 地址（给 App 的 stdlib 进程用）。"""
    return os.getenv("DGTF_HYBRID_RETRIEVAL_URL",
                     "http://127.0.0.1:8774").rstrip("/")


def _lodedb_reading() -> dict:
    """只读：确认嵌入设备是 cuda，绝不静默接受 cpu。

    App 进程没装 torch/lodedb ⇒ 回退探测 8774 sidecar；两者都没有就 available=False。
    """
    direct_err = ""
    try:
        from lodedb import LodeDB
        db = LodeDB(str(kb_path()), model="minilm")
        dev = db.embedding_resolution.effective_device
        return {"available": True, "effective_device": dev,
                "gpu_ok": dev == "cuda", "via": "direct",
                "fallback_reason": db.embedding_resolution.fallback_reason}
    except Exception as e:
        direct_err = f"{type(e).__name__}: {str(e)[:160]}"

    probe = _probe(retrieval_url() + "/health", timeout=1.5)
    if probe.get("ok"):
        try:
            body = json.loads(probe.get("body") or "{}")
        except Exception:
            body = {}
        dev = str(body.get("effective_device") or "")
        return {"available": bool(body.get("ok")),
                "effective_device": dev,
                "gpu_ok": bool(body.get("gpu_ok")) or dev == "cuda",
                "via": "bridge", "fallback_reason": direct_err,
                "service": body}
    return {"available": False, "via": "none", "error": direct_err,
            "service_error": probe.get("error")}


def health_snapshot() -> dict:
    """四通道健康读数。legacy 模式也返回完整结构，方便 App 侧统一展示。"""
    sel = select()
    return {
        "mode": mode(),
        "forge": {
            **_probe(forge_url().replace("/v1", "/v1/models")),
            **_pkg_available("forge"),
        },
        "orchestration": _pkg_available("microAgents"),
        "retrieval": _lodedb_reading(),
        "retrieval_service": _probe(retrieval_url() + "/health", timeout=1.5),
        "shim": _probe(shim_url().replace("/v1", "/v1/models"), timeout=0.3),
        # llama-server（Qwen3.6-35B-A3B）—— 端口 8080，OpenAI 兼容
        "llama": _probe(llama_url().replace("/v1", "/v1/models"), timeout=3.0),
        "ollama": _probe(ollama_url().replace("/v1", "/v1/models"), timeout=2.0),
        "upstream": upstream(),
        "auto": auto_enabled(),
        "policy": policy(),
        "selection": sel,
        "paths": {"forge": forge_url(), "shim": shim_url(),
                  "llama": llama_url(), "ollama": ollama_url(),
                  "kb": str(kb_path()), "retrieval": retrieval_url()},
    }


def hybrid_ready() -> bool:
    """hybrid 真正可用的硬条件：Forge 通 + 嵌入在 GPU 上。"""
    h = health_snapshot()
    return bool(h["forge"]["ok"] and h["retrieval"].get("gpu_ok"))


def preset_overrides(task: str | None = None) -> dict:
    """hybrid 模式的 api.* 覆盖；调用方自己决定是否 apply，不写生产配置。"""
    if mode() != "hybrid":
        return {}
    sel = select(task=task)
    is_llama = str(sel.get("upstream") or "") == "llama"
    model = ("qwen3.6-35b-a3b" if is_llama
             else "qwen3:4b-instruct-cpu")
    return {
        "api.base_url": primary_base_url(task=task),
        "api.key": "local-shim",
        "api.default_model": model,
        "api.reasoner_model": model,
        "api.timeout": 240,
        "web_search.enabled": False,
        # ★ 本地双判/自省端点跟随上游选路（2026-12-23）：llama 上游时指向
        #   8080 + qwen3.6-35b-a3b（OpenAI 兼容 /v1），不再是写死的 Forge 4B。
        "output.local_llm.url": (llama_url() if is_llama
                                 else forge_url()).rstrip("/"),
        "output.local_llm.model": ("qwen3.6-35b-a3b" if is_llama
                                   else "qwen3:4b-instruct-cpu"),
    }


if __name__ == "__main__":
    print(json.dumps(health_snapshot(), ensure_ascii=False, indent=2))
