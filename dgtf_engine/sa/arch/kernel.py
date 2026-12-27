# -*- coding: utf-8 -*-
"""Port of dgtf_engine/dgtf_v2 as Super Agent's kernel.

The ported files live in dgtf_engine/sa/v2_port/ and are generated
by scripts/port_dgtf_v2_kernel.py. This module is the thin facade the 11
layers use, so callers don't depend on the original dgtf_engine path.
"""
from __future__ import annotations

import sys
from pathlib import Path

from dgtf_engine.sa.arch import contracts

PKG = "dgtf_engine.sa.v2_port"
KEY_MODULES = (
    "contracts", "scheduler", "memory", "orchestrator", "dgtf_oracle",
    "route_selector", "output_scheduler", "audit_stages", "publication",
    "external_validation", "layer_state_machine", "evidence", "fact_flow",
    "quality_definition", "provenance", "human_signoff",
)


def _port_root() -> Path:
    try:
        from dgtf_engine.sa import v2_port as _port
        return Path(_port.__file__).resolve().parent
    except Exception:
        return (Path(__file__).resolve().parents[3]
                / "dgtf_super_agent" / "src" / "dgtf_v2_port")


def _engine_ver(name: str) -> tuple:
    """从 `Meta-DGTF-V2.4.6.py` 提取版本元组 (2, 4, 6)。"""
    import re as _re
    m = _re.search(r"V(\d+(?:\.\d+)+)", str(name or ""))
    if not m:
        return (0,)
    return tuple(int(x) for x in m.group(1).split("."))


def _production_engine_version() -> tuple:
    """主引擎目录里的**最高**版本（按数字元组，不按字符串）。"""
    d = _port_root().parent.parent / "dgtf_v2" / "engine"
    if not d.is_dir():
        return (0,)
    vers = [_engine_ver(p.name) for p in d.glob("Meta-DGTF-V*.py")]
    return max(vers) if vers else (0,)


def _ver_text(v: tuple) -> str:
    return ".".join(str(x) for x in v) if v and v != (0,) else ""


def status() -> dict:
    """Kernel port status: manifest counts, key imports, engine snapshot."""
    out = {"ok": False, "pkg": PKG, "root": str(_port_root()),
           "modules": 0, "imports": {}, "engine": "", "error": ""}
    try:
        from dgtf_engine.sa.v2_port import port_info
        out.update({"modules": int(port_info.MODULE_COUNT),
                    "engine": str(port_info.ENGINE_FILE)})
    except Exception as exc:  # noqa: BLE001
        out["error"] = "port_info: %s: %s" % (type(exc).__name__, str(exc)[:200])
    import importlib
    bad = []
    for name in KEY_MODULES:
        try:
            importlib.import_module(PKG + "." + name)
            out["imports"][name] = "ok"
        except Exception as exc:  # noqa: BLE001
            out["imports"][name] = "%s: %s" % (type(exc).__name__,
                                               str(exc)[:160])
            bad.append(name)
    engine = _port_root() / "engine" / "Meta-DGTF-V2.4.29.py"
    out["engine_exists"] = engine.is_file()
    # ★ 版本漂移显式化：kernel 跑的是移植快照，可能与主引擎不同步。
    #   只报数、不改执行路径（换执行路径需用户确认）。
    snap_v = _engine_ver(engine.name)
    prod_v = _production_engine_version()
    out["engine_version"] = _ver_text(snap_v)
    out["production_engine_version"] = _ver_text(prod_v)
    out["engine_stale"] = bool(prod_v > snap_v)
    out["ok"] = (not bad) and out["engine_exists"] and out["modules"] > 0
    return out


def pack(task: str, answer: str = "", evidence=None, meta=None) -> dict:
    """Build a minimal DGTF pack for kernel audit/output/external calls."""
    urls = []
    for x in (evidence or []):
        if isinstance(x, dict):
            u = str(x.get("url") or x.get("citation") or "").strip()
            if u:
                urls.append(u)
        elif isinstance(x, str) and x.startswith(("http://", "https://")):
            urls.append(x)
    trace = []
    for lane in ("0", "1", "both", "all"):
        if isinstance(meta, dict) and lane in (meta.get("executed") or []):
            trace.append({"layer": lane, "action": "executed"})
    return {
        "schema": "meta_dgtf.kernel_pack.v1",
        "question": str(task or "")[:60000],
        "route": ["0", "1", "both", "all"],
        "max_tokens": 0,
        "max_minutes": 0,
        "answer_summary": {"answer": str(answer or "")},
        "answer": str(answer or ""),
        "quality": {"answer_ready": bool(str(answer or "").strip()),
                    "answer_quality": "unverified",
                    "answer_ready_reason": "" if str(answer or "").strip()
                    else "empty_answer"},
        "retrieval": {"urls": urls},
        "pools": {},
        "views": {},
        "layer_scheduler": {"trace": trace, "state": {},
                            "jump_stack": {}, "executed_layers": []},
        "solve_decision": {},
        "all_closure": {},
        "both_argument": {},
        "oracle_panel": {},
        "meta": dict(meta or {}),
    }


def oracle_route(task: str, pack_data: dict = None) -> dict:
    """Use the ported DGTFOracle to choose a route family."""
    from dgtf_engine.sa.v2_port.dgtf_oracle import DGTFOracle
    pack_data = pack_data or pack(task)
    return DGTFOracle().choose_fused(pack_data)


def output_schedule(pack_data: dict, mode: str = "hybrid") -> dict:
    from dgtf_engine.sa.v2_port.output_scheduler import dispatch
    return dispatch(pack_data, mode=mode)


def audit_pack(pack_data: dict) -> dict:
    from dgtf_engine.sa.v2_port.audit_stages import (
        audit_post_input, audit_pre_input, audit_pre_output, audit_runtime)
    reports = {
        "pre_input": audit_pre_input(pack_data),
        "post_input": audit_post_input(pack_data),
        "runtime": audit_runtime(pack_data),
        "pre_output": audit_pre_output(pack_data),
    }
    statuses = [str((v or {}).get("status") or "warn")
                for v in reports.values()]
    status = "fail" if "fail" in statuses else (
        "warn" if "warn" in statuses else "pass")
    return {"schema": contracts.AUDIT_SCHEMA, "status": status,
            "reports": reports}


def external_validate(pack_data: dict, ai=None, human=None) -> dict:
    from dgtf_engine.sa.v2_port.external_validation import (
        auto_validate, deterministic)
    return {"deterministic": deterministic(pack_data),
            "auto": auto_validate(pack_data, ai=ai, human=human)}


def layer_contracts() -> dict:
    from dgtf_engine.sa.v2_port.contracts import LAYER_CONTRACTS
    return {str(k): v for k, v in dict(LAYER_CONTRACTS).items()}


def engine_path() -> str:
    return str(_port_root() / "engine" / "Meta-DGTF-V2.4.29.py")

def _extract_answer(pack: dict) -> str:
    a = (pack or {}).get("answer_summary")
    if isinstance(a, dict):
        for k in ("answer", "content", "text"):
            if str(a.get(k) or "").strip():
                return str(a.get(k))
    return str((pack or {}).get("standalone_answer")
               or (pack or {}).get("answer") or "")


def _pack_lanes(pack: dict) -> dict:
    lanes = {}
    dt = dict((pack or {}).get("decision_trace") or {})
    for lane, row in dict(dt.get("layers") or {}).items():
        lid = str(lane)
        if lid not in ("0", "1", "both", "all"):
            continue
        r = dict(row or {})
        product = str(r.get("product") or r.get("manifest") or "")
        if product or r.get("entered"):
            lanes[lid] = {"lane": lid,
                          "status": "done" if product or r.get("entered") else "error",
                          "output": product[:4000],
                          "summary": "kernel layer " + lid}
    if not lanes:
        for lane in ("0", "1", "both", "all"):
            v = dict(((pack or {}).get("views") or {}).get(lane) or {})
            if v:
                lanes[lane] = {"lane": lane, "status": "done",
                               "output": str(v.get("manifest") or v.get("output") or "")[:4000],
                               "summary": "kernel view " + lane}
    return lanes


def _latest_pack(root: Path, since: float) -> Path | None:
    out_dir = Path(root) / "outputs"
    if not out_dir.is_dir():
        return None
    best = None
    for p in out_dir.glob("*.packed.json"):
        try:
            m = p.stat().st_mtime
        except Exception:
            continue
        if m >= float(since) - 2.0 and (best is None or m > best[0]):
            best = (m, p)
    return best[1] if best else None


def run_engine(task: str, ctx: dict = None, emit=None,
               timeout_s: float = 300.0) -> dict:
    """Run the ported production engine snapshot as a subprocess.

    Explicit opt-in only (ctx.engine="kernel_engine" / prefer_backend="kernel");
    it calls the real engine, so it can take minutes and needs API keys.
    """
    import json
    import os
    import re
    import subprocess
    import time
    c = dict(ctx or {})
    root = Path(c.get("root") or contracts.default_root()).resolve()
    eng = Path(engine_path())
    if not eng.is_file():
        return {"ok": False, "error": "engine_missing", "answer": "",
                "lanes": {}, "ms": 0}
    route = c.get("route") or "0,1,both,all"
    if isinstance(route, (list, tuple)):
        route = ",".join(str(x) for x in route)
    rounds = int(c.get("rounds") or 1)
    max_minutes = float(c.get("max_minutes") or 0)
    cmd = [str(Path(sys.executable)), "-u", str(eng),
           "--standalone-answer", "--quiet", "--route", str(route),
           "--rounds", str(max(1, rounds))]
    if max_minutes > 0:
        cmd += ["--max-minutes", str(max_minutes)]
    cmd.append(str(task or ""))
    env = dict(os.environ)
    env["PYTHONPATH"] = str(contracts.default_root()) + os.pathsep + env.get("PYTHONPATH", "")
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    t0 = time.time()
    if emit:
        try:
            emit({"type": "tool_call", "phase": "kernel_engine",
                  "tool": "kernel_engine_start",
                  "args": {"engine": eng.name, "route": str(route)}})
        except Exception:
            pass
    try:
        p = subprocess.run(cmd, cwd=str(contracts.default_root()), env=env,
                           capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=max(10.0, float(timeout_s)))
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout", "answer": "",
                "lanes": {}, "ms": int((time.time() - t0) * 1000)}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "error": "%s: %s" % (type(exc).__name__, str(exc)[:200]),
                "answer": "", "lanes": {}, "ms": int((time.time() - t0) * 1000)}
    text = (p.stdout or "") + "\n" + (p.stderr or "")
    path = None
    m = re.search(r"已保存[:：]\s*(.+?\.md)\s*$", text, re.MULTILINE)
    if m:
        cand = Path(m.group(1).strip())
        if not cand.is_absolute():
            cand = contracts.default_root() / cand
        path = cand.with_name(cand.stem + ".packed.json")
    if path is None or not Path(path).is_file():
        path = _latest_pack(root, t0)
    pack = {}
    if path is not None:
        try:
            pack = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception:
            pack = {}
    answer = _extract_answer(pack)
    lanes = _pack_lanes(pack)
    ok = p.returncode == 0 and bool(answer.strip())
    if emit:
        try:
            emit({"type": "tool_result", "phase": "kernel_engine",
                  "tool": "kernel_engine",
                  "ok": bool(ok), "result": "answer=%d chars pack=%s"
                  % (len(answer), Path(path).name if path else "?")})
        except Exception:
            pass
    return {"ok": ok, "answer": answer,
            "error": "" if ok else "rc=%s answer_empty" % p.returncode,
            "pack": pack, "pack_path": str(path or ""),
            "lanes": lanes, "ms": int((time.time() - t0) * 1000),
            "stdout_tail": (p.stdout or "")[-4000:],
            "stderr_tail": (p.stderr or "")[-2000:],
            "engine": str(eng), "rc": int(p.returncode)}
