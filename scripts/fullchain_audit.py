# -*- coding: utf-8 -*-
"""全链路离线审计：pack → sidecar → DGTF trace → 道审语义 → 研究议程。

不启动 HTTP、不调云；只验证同一条链上的真实函数能接起来。
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "dgtf_engine"))
sys.path.insert(0, str(ROOT / "dgtf_engine" / "dgtf_v2"))
sys.path.insert(0, str(ROOT / "dgtf_app"))
sys.path.insert(0, str(ROOT / "scripts"))


def _latest_pack():
    fs = sorted((ROOT / "outputs").glob("*.packed.json"),
                key=lambda p: p.stat().st_mtime, reverse=True)
    for p in fs:
        try:
            d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
            if ((d.get("layer_scheduler") or {}).get("goal") or {}).get("reached_end") is not True:
                continue
            views = d.get("views") or {}
            if any("dry-layer" in str((v or {}).get("stop_reason") or "")
                   for v in views.values() if isinstance(v, dict)):
                continue
            return p
        except Exception:  # noqa: BLE001
            continue
    # 没有 completed 时退回最近一个真正执行过层的产物
    for p in fs:
        try:
            d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
            if (d.get("layer_scheduler") or {}).get("executed_layers"):
                return p
        except Exception:  # noqa: BLE001
            continue
    return fs[0] if fs else None


def main() -> int:
    stages = []
    t0 = time.time()
    pk = _latest_pack()
    stages.append({"stage": "find_pack", "ok": bool(pk),
                   "detail": str(pk) if pk else "no packed"})
    if not pk:
        out = {"schema": "dgtf.fullchain.v1", "ok": False, "stages": stages,
               "wall_s": round(time.time() - t0, 3)}
        _write(out); return 1
    d = json.loads(pk.read_text(encoding="utf-8", errors="replace"))

    # 0a) 本地推理服务（只读 health；不启动/不重启）
    # ★ 2026-12-16：legacy 0.5B 8772 在 hybrid 模式已退役（App 2.16.125 起）；
    #   原判据只探 8772 ⇒ 正常 hybrid 部署被判红。先探 legacy 8772，不通再探
    #   hybrid llama-server 8080 /health（200 且 status=ok/ready 才算可用）。
    def _local_health(url, want):
        import urllib.request
        with urllib.request.urlopen(url, timeout=3) as resp:
            if int(getattr(resp, "status", 200) or 200) != 200:
                raise RuntimeError("http %s" % getattr(resp, "status", 0))
            h = json.loads(resp.read().decode("utf-8", errors="replace"))
        ok = bool(h.get("ok")) or str(h.get("status") or "").lower() in want
        return ok, h

    try:
        _ok, _h = _local_health("http://127.0.0.1:8772/health", ("ready",))
        stages.append({"stage": "local_service", "ok": _ok,
                       "detail": {"mode": "legacy_8772",
                                  "status": _h.get("status"),
                                  "model": Path(str(_h.get("model") or "")).name,
                                  "queue_depth": _h.get("queue_depth")}})
    except Exception as e:  # noqa: BLE001
        _legacy_err = repr(e)[:160]
        try:
            _ok2, _h2 = _local_health("http://127.0.0.1:8080/health", ("ok", "ready"))
            stages.append({"stage": "local_service", "ok": _ok2,
                           "detail": {"mode": "hybrid_llama_8080",
                                      "status": _h2.get("status") or "ok",
                                      "legacy_err": _legacy_err}})
        except Exception as e2:  # noqa: BLE001
            stages.append({"stage": "local_service", "ok": False,
                           "detail": "legacy 8772: %s | hybrid 8080: %s"
                                     % (_legacy_err, repr(e2)[:160])})

    # 0b) 云凭证（只查配置存在，不发请求/不花钱）
    try:
        env = {}
        ep = ROOT / ".env"
        if ep.is_file():
            for ln in ep.read_text(encoding="utf-8", errors="replace").splitlines():
                if "=" in ln and not ln.strip().startswith("#"):
                    k, v = ln.split("=", 1)
                    env[k.strip()] = v.strip()
        ok = bool(env.get("DGTF_API_KEY"))
        stages.append({"stage": "cloud_credential", "ok": ok,
                       "detail": {"configured": ok, "network_called": False}})
    except Exception as e:  # noqa: BLE001
        stages.append({"stage": "cloud_credential", "ok": False, "detail": repr(e)[:160]})

    # 0c) App 引擎选择
    try:
        import engine_runner as ER  # type: ignore
        eng = ER.find_engine()
        stages.append({"stage": "engine_selection", "ok": bool(eng),
                       "detail": {"engine": Path(eng).name if eng else ""}})
    except Exception as e:  # noqa: BLE001
        stages.append({"stage": "engine_selection", "ok": False, "detail": repr(e)[:160]})

    # 1) App 侧 sidecar
    try:
        import engine_runner as ER  # type: ignore
        side = ER.write_ontology_sidecar(pk)
        ok = bool(side) and Path(side).is_file()
        stages.append({"stage": "app_sidecar", "ok": ok, "detail": side or ""})
        side_data = json.loads(Path(side).read_text(encoding="utf-8")) if ok else {}
    except Exception as e:  # noqa: BLE001
        stages.append({"stage": "app_sidecar", "ok": False, "detail": repr(e)[:160]})
        side_data = {}

    # 2) DGTF-Core trace + ontology
    try:
        from dgtf_v2.formal.dgtf_core import build_trace, validate_pack
        tr = build_trace(d)
        vr = validate_pack(d)
        ok = bool(tr.get("ontology")) and not vr.get("hard_failures")
        _bd = d.get("budget") if isinstance(d.get("budget"), dict) else {}
        stages.append({"stage": "dgtf_trace", "ok": ok,
                       "detail": {"fidelity": vr.get("fidelity"),
                                  "hard": vr.get("hard_failures"),
                                  "ontology": bool(tr.get("ontology")),
                                  "budget": {"used": _bd.get("used_tokens"),
                                             "effective_stop": _bd.get("effective_stop"),
                                             "ops_stop": _bd.get("ops_stop"),
                                             "stop_reason": _bd.get("stop_reason"),
                                             "stop_stage": _bd.get("stop_stage")}}})
    except Exception as e:  # noqa: BLE001
        stages.append({"stage": "dgtf_trace", "ok": False, "detail": repr(e)[:160]})

    # 3) 道审语义告警
    try:
        from dao_audit import _semantic_signals
        sem = _semantic_signals(d)
        stages.append({"stage": "dao_semantic", "ok": True,
                       "detail": {"signals": sem.get("signals"),
                                  "semantic_veto_ready": bool(sem.get("signals"))}})
    except Exception as e:  # noqa: BLE001
        stages.append({"stage": "dao_semantic", "ok": False, "detail": repr(e)[:160]})

    # 4) 研究议程
    try:
        from research_agenda_check import check as agenda_check
        ag = agenda_check()
        stages.append({"stage": "research_agenda", "ok": bool(ag.get("ok")),
                       "detail": {"n": ag.get("n"),
                                  "all_not_started": ag.get("all_not_started")}})
    except Exception as e:  # noqa: BLE001
        stages.append({"stage": "research_agenda", "ok": False, "detail": repr(e)[:160]})

    # 5) sidecar 与 trace 读数一致（不要求完全相等，只查关键字段）
    try:
        ont = side_data or {}
        key_ok = all(k in ont for k in ("zero", "tension", "integration",
                                        "generativity", "falsifiability",
                                        "traversal", "dao"))
        stages.append({"stage": "sidecar_trace_contract", "ok": key_ok,
                       "detail": {"schema": ont.get("schema")}})
    except Exception as e:  # noqa: BLE001
        stages.append({"stage": "sidecar_trace_contract", "ok": False, "detail": repr(e)[:160]})

    # 6) 三 traversal policy 真实起点/终点证据
    try:
        _want = {"descend": ("1", "0"), "ascend": ("0", "1"),
                 "dialectic": ("descend|ascend", "all")}
        _files = {"descend": "layer_scheduler_descend_real_20261104.json",
                  "ascend": "layer_scheduler_ascend_real_20261104.json",
                  "dialectic": "layer_scheduler_dialectic_real_20261104.json"}
        _checks = {}
        for _p, (_st, _en) in _want.items():
            _d = json.loads((ROOT / "docs" / _files[_p]).read_text(encoding="utf-8"))
            _g = _d.get("goal") or {}
            _checks[_p] = bool(_g.get("reached_end") is True
                               and str(_g.get("start")) == _st
                               and str(_g.get("end")) == _en)
        stages.append({"stage": "traversal_policies", "ok": all(_checks.values()),
                       "detail": _checks})
    except Exception as e:  # noqa: BLE001
        stages.append({"stage": "traversal_policies", "ok": False, "detail": repr(e)[:160]})

    ok = all(s["ok"] for s in stages)
    out = {"schema": "dgtf.fullchain.v1", "ok": ok,
           "wall_s": round(time.time() - t0, 3), "pack": pk.name,
           "stages": stages,
           "note": "离线下同一条链；不启动 HTTP/不调云；sidecar 与 trace 均来自真实函数"}
    _write(out)
    print(json.dumps({"ok": ok, "pack": pk.name,
                      "stages": [{"stage": s["stage"], "ok": s["ok"]} for s in stages]},
                     ensure_ascii=False, indent=1))
    return 0 if ok else 1


def _write(out: dict) -> None:
    p = ROOT / "docs" / "fullchain_latest.json"
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("out ->", p)


if __name__ == "__main__":
    raise SystemExit(main())

