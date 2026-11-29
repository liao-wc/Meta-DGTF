# -*- coding: utf-8 -*-
"""Meta-DGTF 纯本地混合生态 · 部署兼容与动态调优面（2026-11-28）

把 Meta-DGTF 本机生态（wackMall Qwen3.6 / Forge / Qwen3-4B / LodeDB / microAgents /
本机技能 / token-saver / adapter pool / 错误纠正 / 审计录像）与 Meta-DGTF SA
的既有 11 层契约收在一张**只读**读数表里：

  compatibility()  每件组件的真实状态 + 是否阻塞 legacy / hybrid / SA
  checklist()      部署清单（每项带可复跑命令，不报假绿）
  tune()           动态调优计划（上游 / token 臂 / 适配器 / 技能开关）
  status()         给 /api/self/hybrid_ecosystem 的单次快照

红线：
1. 默认 legacy：本模块只报数，不改 api.*、不改答案、不碰 11 层契约。
2. 不写 dgtf_config.yaml、不写 outputs/、不自动发布、不自动上传。
3. 缺服务/缺包一律 degraded / off，绝不把 unavailable 报成 ok。
4. tune() 默认只落调优读数（dgtf_memory/），不改进程环境；
   真正的动态上游选择由 hybrid_chain 在 DGTF_HYBRID_AUTO=1 时按健康/时延做。
"""
from __future__ import annotations

import importlib.util
import json
import os
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TUNING_FILE = ROOT / "dgtf_memory" / "hybrid_ecosystem_tuning.json"
CACHE_TTL = 10.0
_CACHE: dict = {"t": 0.0, "val": None}
SERVICE = {
    "forge_8081": "http://127.0.0.1:8081/v1/models",
    "llama_8080": "http://127.0.0.1:8080/v1/models",
    "ollama_11434": "http://127.0.0.1:11434/v1/models",
}


def _flag(name: str, default: str = "0") -> bool:
    v = str(os.getenv(name, default)).strip().lower()
    return v not in ("0", "false", "off", "no", "")


def _pkg(name: str) -> dict:
    try:
        spec = importlib.util.find_spec(name)
        if spec is None:
            return {"available": False, "version": None}
        mod = __import__(name)
        return {"available": True,
                "version": str(getattr(mod, "__version__", "?"))}
    except Exception as exc:  # noqa: BLE001
        return {"available": False,
                "version": None, "error": type(exc).__name__}


def _get(url: str, timeout: float = 2.0) -> dict:
    t0 = time.time()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as r:
            raw = r.read(65536).decode("utf-8", "replace")
        try:
            body = json.loads(raw)
        except Exception:
            body = {"raw": raw[:200]}
        return {"ok": True, "ms": round((time.time() - t0) * 1000, 1),
                "body": body, "url": url}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "ms": round((time.time() - t0) * 1000, 1),
                "error": f"{type(exc).__name__}: {str(exc)[:120]}", "url": url}


def _models(probe: dict) -> list:
    body = probe.get("body") or {}
    return [str(x.get("id")) for x in (body.get("data") or [])
            if isinstance(x, dict)]


def _contract() -> dict:
    try:
        from dgtf_super_agent.src.dgtf_arch import contracts
        layers = list(getattr(contracts, "LAYERS", []) or [])
        return {"ok": len(layers) == 11, "n_layers": len(layers)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "n_layers": 0,
                "error": type(exc).__name__ + ": " + str(exc)[:100]}


def _hybrid() -> dict:
    try:
        from dgtf_app import hybrid_chain as hc
        snap = hc.health_snapshot()
        # ★ 环境变量未显式覆盖时，以控制面 mode 文件为准：
        #   否则默认回退 legacy，会与部署实际 mode=hybrid 不一致。
        try:
            import os as _os
            if not str(_os.getenv("DGTF_LOCAL_CHAIN") or "").strip():
                _mf = ROOT / "dgtf_memory" / "hybrid_chain_mode.json"
                _md = json.loads(_mf.read_text(encoding="utf-8"))
                snap = dict(snap or {})
                for _k in ("mode", "auto", "policy", "upstream",
                           "global_overlay", "cloud_enabled",
                           "external_enabled", "local_only", "llm_lane"):
                    if _k in _md:
                        snap[_k] = _md.get(_k)
                snap["mode_source"] = "mode_file"
        except Exception:
            pass
        return snap
    except Exception as exc:  # noqa: BLE001
        return {"mode": "legacy", "error": type(exc).__name__ + ": "
                + str(exc)[:120], "forge": {}, "shim": {}, "llama": {},
                "retrieval": {}, "orchestration": {}, "selection": {}}


def _skills() -> dict:
    try:
        from dgtf_super_agent.src import workbuddy_skills as ws
        return {"ok": True, "n_tools": len(ws.TOOLS),
                "available": ws.available(),
                "publish_requires_confirm": [
                    t["name"] for t in ws.TOOLS
                    if t.get("requires_user_confirm")]}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "n_tools": 0, "available": {},
                "error": type(exc).__name__ + ": " + str(exc)[:100]}


def _token() -> dict:
    try:
        from dgtf_app import token_router as tr
        s = tr.status()
        return {"ok": True, "enabled": s.get("enabled"),
                "selected": s.get("selected"), "arm": s.get("arm"),
                "arms": s.get("arms")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "enabled": False,
                "error": type(exc).__name__ + ": " + str(exc)[:100]}


def _adapters() -> dict:
    try:
        from dgtf_app import adapter_pool as ap
        s = ap.status()
        return {"ok": True, "total": s.get("total"),
                "by_role": s.get("by_role"),
                "selected_judge": s.get("selected_judge"),
                "selected_selfcheck": s.get("selected_selfcheck")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "total": 0, "by_role": {},
                "error": type(exc).__name__ + ": " + str(exc)[:100]}


def _ecc() -> dict:
    try:
        from dgtf_app import error_correction_capture as ecc
        s = ecc.status()
        return {"ok": True, "total": s.get("total"),
                "error_correction": s.get("error_correction"),
                "open": s.get("open")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": type(exc).__name__ + ": " + str(exc)[:100]}


def _audit() -> dict:
    try:
        from dgtf_super_agent.src import audit_recorder as ar
        s = ar.status()
        return {"ok": True, "enabled": s.get("enabled"),
                "ffmpeg": s.get("ffmpeg")}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "enabled": False,
                "error": type(exc).__name__ + ": " + str(exc)[:100]}


def readings() -> dict:
    """真实探测所有本地通道（含 8772 health / 8773 models / 8080 / 8081）。"""
    probes = {k: _get(u, timeout=3.0 if "8080" in u else 2.0)
              for k, u in SERVICE.items()}
    h = _hybrid()
    sel = h.get("selection") or {}
    try:
        from dgtf_super_agent.src.dgtf_arch import dnt_phase as dp
        dnt = {"enabled": dp.enabled(), "available": True}
    except Exception as exc:  # noqa: BLE001
        dnt = {"enabled": False, "available": False,
               "error": type(exc).__name__ + ": " + str(exc)[:100]}
    return {
        "at": time.time(),
        "mode": h.get("mode") or "legacy",
        "auto": bool(h.get("auto")),
        "policy": h.get("policy"),
        "selection": sel,
        "contract": _contract(),
        "services": {
            "forge_8081": {
                "ok": bool(probes["forge_8081"].get("ok")
                           and _models(probes["forge_8081"])),
                "ms": probes["forge_8081"].get("ms"),
                "models": _models(probes["forge_8081"]),
                "error": probes["forge_8081"].get("error")},
            "llama_8080": {
                "ok": bool(probes["llama_8080"].get("ok")
                           and _models(probes["llama_8080"])),
                "ms": probes["llama_8080"].get("ms"),
                "models": _models(probes["llama_8080"]),
                "error": probes["llama_8080"].get("error")},
            "ollama_11434": {
                "ok": bool(probes["ollama_11434"].get("ok")
                           and _models(probes["ollama_11434"])),
                "ms": probes["ollama_11434"].get("ms"),
                "models": _models(probes["ollama_11434"]),
                "error": probes["ollama_11434"].get("error")},
        },
        "retrieval": h.get("retrieval") or {},
        "retrieval_service": h.get("retrieval_service") or {},
        "orchestration": h.get("orchestration") or {},
        "dnt": dnt,
        "skills": _skills(),
        "token_router": _token(),
        "adapters": _adapters(),
        "error_correction": _ecc(),
        "audit_recorder": _audit(),
        "paths": h.get("paths") or {},
    }


def compatibility(snap: dict | None = None) -> dict:
    """组件 × 用途 的兼容矩阵；blocking 只算该用途真正必需的组件。"""
    s = snap or readings()
    svc = s.get("services") or {}
    ret = s.get("retrieval") or {}
    skills = s.get("skills") or {}
    token = s.get("token_router") or {}
    adp = s.get("adapters") or {}
    dnt = s.get("dnt") or {}
    orch = s.get("orchestration") or {}
    contract = s.get("contract") or {}

    comps = [
        {"id": "inference_8772", "layer": "旧本地链 / 0.5B（hybrid 已退役）",
         "required_for": ["legacy"], "status":
         "ok" if svc.get("inference_8772", {}).get("ok") else "off",
         "detail": svc.get("inference_8772")},
        {"id": "shim_8773", "layer": "旧 OpenAI 适配层（hybrid 已退役）",
         "required_for": ["legacy"], "status":
         "ok" if svc.get("shim_8773", {}).get("ok") else "off",
         "detail": svc.get("shim_8773")},
        {"id": "ollama_11434", "layer": "快通道 / Qwen3-4B（Ollama, CPU pinned）",
         "required_for": ["hybrid"], "status":
         "ok" if svc.get("ollama_11434", {}).get("ok") else "degraded",
         "detail": svc.get("ollama_11434")},
        {"id": "forge_8081", "layer": "护栏代理",
         "required_for": ["hybrid"], "status":
         "ok" if svc.get("forge_8081", {}).get("ok") else "degraded",
         "detail": svc.get("forge_8081")},
        {"id": "lodedb", "layer": "GPU 检索",
         "required_for": ["hybrid"],
         "status": "ok" if ret.get("gpu_ok") else (
             "degraded" if ret.get("available") else "unavailable"),
         "detail": ret},
        {"id": "llama_8080", "layer": "语言语义 / Qwen3.6-35B-A3B（可选主推理）",
         "required_for": [], "status":
         "ok" if svc.get("llama_8080", {}).get("ok") else "off",
         "detail": svc.get("llama_8080")},
        {"id": "microAgents", "layer": "编排 schema",
         "required_for": [], "status":
         "ok" if orch.get("available") else "unavailable", "detail": orch},
        {"id": "dnt_phase", "layer": "L5 承诺闸（DNT 五原语）",
         "required_for": [], "status":
         "ok" if dnt.get("available") and dnt.get("enabled") else (
             "off" if dnt.get("available") else "unavailable"), "detail": dnt},
        {"id": "workbuddy_skills", "layer": "本机技能工具面",
         "required_for": [], "status":
         "ok" if skills.get("ok") else "unavailable", "detail": skills},
        {"id": "token_router", "layer": "省 token 兄弟臂",
         "required_for": [], "status":
         "ok" if token.get("ok") and token.get("enabled") else (
             "off" if token.get("ok") else "unavailable"), "detail": token},
        {"id": "adapter_pool", "layer": "LoRA 角色选臂",
         "required_for": [], "status":
         "ok" if adp.get("ok") and (adp.get("total") or 0) > 0 else "unavailable",
         "detail": adp},
        {"id": "sa_contract", "layer": "SA 11 层契约",
         "required_for": ["sa"], "status":
         "ok" if contract.get("ok") else "degraded", "detail": contract},
    ]
    legacy_ready = all(c["status"] == "ok" for c in comps
                       if "legacy" in c["required_for"])
    hybrid_ready = all(c["status"] == "ok" for c in comps
                       if "hybrid" in c["required_for"]) and bool(
        svc.get("llama_8080", {}).get("ok")
        or svc.get("forge_8081", {}).get("ok")
        or svc.get("ollama_11434", {}).get("ok"))
    sa_ready = bool(contract.get("ok")) and (
        hybrid_ready if s.get("mode") == "hybrid" else legacy_ready)
    want = ["hybrid"] if s.get("mode") == "hybrid" else ["legacy"]
    blocking = [c["id"] for c in comps
                if c["status"] != "ok" and any(x in c["required_for"]
                                               for x in want)]
    hybrid_blocking = [c["id"] for c in comps
                       if c["status"] != "ok"
                       and "hybrid" in c["required_for"]]
    return {"schema": "hybrid_ecosystem_compat_v1",
            "mode": s.get("mode"), "at": s.get("at"),
            "legacy_ready": legacy_ready, "hybrid_ready": hybrid_ready,
            "sa_ready": sa_ready, "blocking": blocking,
            "hybrid_blocking": hybrid_blocking,
            "components": comps}


def checklist(snap: dict | None = None) -> list:
    """部署清单：每项 ok 必须由真实读数支撑，带可复跑命令。"""
    s = snap or readings()
    svc = s.get("services") or {}
    try:
        from dgtf_app import local_chain as lc
        start_svc = " ".join(lc.service_start_cmd() or [])
        start_shim = " ".join(lc.shim_start_cmd() or [])
    except Exception:  # noqa: BLE001
        start_svc = start_shim = ""
    py = "local_model/envs/dgtf_llm_env/Scripts/python.exe"
    ollama = svc.get("ollama_11434", {}) or {}
    forge = svc.get("forge_8081", {}) or {}
    ollama_models = [str(x) for x in (ollama.get("models") or [])]
    forge_models = [str(x) for x in (forge.get("models") or [])]
    fast_ok = bool(forge.get("ok") and ollama.get("ok")
                   and any("qwen3" in m.lower() for m in forge_models))
    items = [
        {"id": "forge_8081", "ok": bool(forge.get("ok")),
         "detail": forge,
         "fix": (py + " -m forge.proxy --backend-url http://127.0.0.1:11434/v1 "
                 "--backend openai --model qwen3:4b-instruct-cpu "
                 "--host 127.0.0.1 --port 8081")},
        {"id": "ollama_11434", "ok": bool(ollama.get("ok")),
         "detail": ollama,
         "fix": ("tools/ollama/ollama.exe serve；"
                 "ollama create qwen3:4b-instruct-cpu（num_gpu 0）")},
        {"id": "fast_chain", "ok": fast_ok,
         "detail": {"forge_models": forge_models, "ollama_models": ollama_models},
         "fix": "重启 Forge 指向 11434/v1，model=qwen3:4b-instruct-cpu"},
        {"id": "llama_8080", "ok": svc.get("llama_8080", {}).get("ok"),
         "detail": svc.get("llama_8080"),
         "fix": py + " scripts/local_model/start_llama_server.py --port 8080"},
        {"id": "lodedb_cuda", "ok": (s.get("retrieval") or {}).get("gpu_ok"),
         "detail": s.get("retrieval"),
         "fix": ("LLM 环境直接查 LodeDB；App 进程走 sidecar："
                 "local_model/envs/dgtf_llm_env/Scripts/python.exe "
                 "scripts/local_model/lodedb_service.py --port 8774")},
        {"id": "retrieval_sidecar_8774",
         "ok": bool((s.get("retrieval_service") or {}).get("ok"))
         or (s.get("retrieval") or {}).get("via") == "direct",
         "detail": s.get("retrieval_service"),
         "fix": ("启动 8774 sidecar（App 的 stdlib 进程不装 torch/lodedb）")},
        {"id": "sa_contract_11", "ok": (s.get("contract") or {}).get("ok"),
         "detail": s.get("contract"), "fix": "恢复 contracts.LAYERS 11 层"},
        {"id": "engine_hybrid_wiring",
         "ok": "engine_overrides(" in (ROOT / "dgtf_app" / "engine_runner.py")
         .read_text(encoding="utf-8", errors="replace"),
         "detail": "DGTF_LOCAL_CHAIN=hybrid 时任务配置真实切上游",
         "fix": "检查 dgtf_app/engine_runner.py 的 hybrid_chain.engine_overrides 调用"},
        {"id": "skills_sa_gate",
         "ok": "workbuddy_tools" in (ROOT / "dgtf_super_agent" / "src"
                                     / "dgtf_arch" / "app_tools.py")
         .read_text(encoding="utf-8", errors="replace"),
         "detail": "WB_SKILLS_SA=1 时技能进入 SA 工具面",
         "fix": "检查 app_tools.workbuddy_tools()"},
        {"id": "status_api",
         "ok": "/api/self/hybrid_ecosystem" in (ROOT / "dgtf_app"
                                                   / "server.py")
         .read_text(encoding="utf-8", errors="replace"),
         "detail": "只读状态 API", "fix": "在 server.py 接 /api/self/hybrid_ecosystem"},
    ]
    return items


def tune(snap: dict | None = None, persist: bool = True) -> dict:
    """产出动态调优计划；默认只写 dgtf_memory/，不改进程环境。"""
    s = snap or readings()
    compat = compatibility(s)
    sel = s.get("selection") or {}
    try:
        from dgtf_app import hybrid_chain as hc
        hsel = hc.tune()
    except Exception:  # noqa: BLE001
        hsel = sel
    token = s.get("token_router") or {}
    adp = s.get("adapters") or {}
    skills = s.get("skills") or {}
    svc = s.get("services") or {}
    actions = []

    if s.get("mode") == "hybrid":
        if not s.get("auto"):
            actions.append({
                "id": "enable_auto_upstream", "action": "recommend",
                "env": "DGTF_HYBRID_AUTO=1",
                "why": "让选择按 /v1/models 健康 + 时延实时做；关闭时严格按显式 upstream",
                "ready": bool(svc.get("llama_8080", {}).get("ok")
                              and svc.get("forge_8081", {}).get("ok"))})
        actions.append({"id": "upstream", "action": "selected",
                        "value": hsel.get("upstream"),
                        "base_url": hsel.get("base_url"),
                        "reason": hsel.get("reason")})
    else:
        actions.append({"id": "upstream", "action": "none",
                        "why": "legacy 模式不动 api.*；hybrid 是显式开关"})

    actions.append({
        "id": "token_router", "action":
        "use" if token.get("enabled") else "keep_off",
        "value": token.get("selected"),
        "why": "默认关；开时按 UCB 选 lossless_lite/router_lite/cadf/baseline",
        "preserves": "数字/否定/专名"})
    actions.append({
        "id": "adapters", "action": "selected",
        "judge": adp.get("selected_judge"),
        "selfcheck": adp.get("selected_selfcheck"),
        "why": "按角色从真实 adapter 目录选臂，无读数时确定性取首个"})
    actions.append({
        "id": "workbuddy_skills", "action":
        "enable_sa_tools" if (skills.get("ok") and not _flag("WB_SKILLS_SA"))
        else "keep",
        "env": "WB_SKILLS_SA=1",
        "n_tools": skills.get("n_tools"),
        "publish_requires_confirm": skills.get("publish_requires_confirm"),
        "why": "只读工具进 SA 工具面；发布/云服务一律 requires_user_confirm 拒执行"})

    plan = {
        "schema": "hybrid_ecosystem_tuning_v1",
        "at": time.time(),
        "mode": s.get("mode"),
        "compatibility": {k: compat[k] for k in
                          ("legacy_ready", "hybrid_ready", "sa_ready",
                           "blocking")},
        "upstream": hsel,
        "actions": actions,
        "applied": False,
        "note": "本计划只报数；应用需显式设置对应 env 并重启/重跑任务",
    }
    if persist:
        try:
            path = Path(os.getenv("DGTF_WB_ECOSYSTEM_TUNING_PATH",
                                  str(TUNING_FILE)))
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp = path.with_suffix(".tmp")
            tmp.write_text(json.dumps(plan, ensure_ascii=False, indent=1) + "\n",
                           encoding="utf-8")
            tmp.replace(path)
        except Exception:
            pass
    return plan


def status(refresh: bool = False) -> dict:
    now = time.time()
    if (not refresh and _CACHE["val"] is not None
            and now - float(_CACHE["t"] or 0) < CACHE_TTL):
        return dict(_CACHE["val"])
    s = readings()
    compat = compatibility(s)
    local_only = {}
    try:
        from dgtf_app import local_only as _lo
        local_only = _lo.status()
    except Exception:  # noqa: BLE001
        local_only = {"local_only": None, "error": "unavailable"}
    out = {
        "ok": bool(compat["hybrid_ready"] if s.get("mode") == "hybrid"
                   else compat["legacy_ready"]),
        "schema": "hybrid_ecosystem_status_v1",
        "mode": s.get("mode"),
        "auto": s.get("auto"),
        "policy": s.get("policy"),
        "readings": s,
        "compatibility": compat,
        "checklist": checklist(s),
        "local_only": local_only,
        "tuning": tune(s, persist=True),
    }
    _CACHE.update({"t": now, "val": out})
    return dict(out)


def reset_cache() -> None:
    _CACHE["t"] = 0.0
    _CACHE["val"] = None


if __name__ == "__main__":
    print(json.dumps(status(refresh=True), ensure_ascii=False, indent=2))
