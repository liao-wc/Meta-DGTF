# -*- coding: utf-8 -*-
"""DGTF V2 kernel port gate.

Checks:
1. PORT_MANIFEST completeness and file presence.
2. All ported Python files compile.
3. Key modules import (contracts/scheduler/oracle/output/audit/publication/external...).
4. Fidelity vs the original dgtf_engine/dgtf_v2 for deterministic functions.
5. Current engine snapshot (Meta-DGTF-V2.4.1.py) is present and compiles.

Zero network/API; seconds.
"""
import importlib
import importlib.util
import json
import py_compile
import sys
import time as _time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# v2_port 自 M6v 起迁到引擎侧：dgtf_super_agent/src 已清空（见 2.16.589/2.16.590）
PORT = ROOT / "dgtf_engine" / "sa" / "v2_port"
MANIFEST = PORT / "PORT_MANIFEST.json"


def _load_ported(name):
    return importlib.import_module("dgtf_engine.sa.v2_port." + name)


def _sample_pack():
    return {
        "question": "测试问题",
        "route": ["0", "1", "both", "all"],
        "answer_summary": {"answer": "测试答案"},
        "answer": "测试答案",
        "quality": {"answer_ready": True, "answer_quality": "unverified",
                    "answer_ready_reason": ""},
        "retrieval": {"urls": ["https://example.com/a"]},
        "pools": {"0": {"candidates": []}},
        "views": {},
        "layer_scheduler": {"trace": [{"layer": "0", "action": "executed"}],
                            "state": {}, "jump_stack": {}},
        "solve_decision": {},
        "all_closure": {},
        "both_argument": {},
        "oracle_panel": {},
    }


def main() -> int:
    checks = []

    def ck(name, ok, detail=""):
        checks.append({"name": name, "ok": bool(ok), "detail": str(detail)[:300]})
        print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)) if detail and not ok else ""))

    man = {}
    try:
        man = json.loads(MANIFEST.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        ck("manifest.read", False, exc)
    ck("manifest.schema", man.get("schema") ==
       "meta_dgtf.super_agent.kernel_port.v1", man.get("schema"))
    modules = list(man.get("modules") or [])
    ck("manifest.module_count", int(man.get("module_count") or 0) == len(modules)
       and len(modules) >= 130, "count=%d" % len(modules))
    missing = [m for m in modules if not (PORT / m).is_file()]
    ck("manifest.files_present", not missing, missing[:5])
    ck("manifest.no_tests", not any(Path(m).name.startswith("tests")
                                    for m in modules))

    py_files = sorted(PORT.glob("*.py")) + sorted((PORT / "formal").glob("*.py"))
    py_files += [PORT / "engine" / "Meta-DGTF-V2.4.30.py"]
    bad = []
    import tempfile as _tempfile
    _pyc_dir = Path(_tempfile.mkdtemp(prefix="dgtf_pyc_"))
    for p in py_files:
        _last = None
        for _try in range(3):
            try:
                py_compile.compile(
                    str(p), cfile=str(_pyc_dir / (p.stem + ".pyc")),
                    doraise=True)
                _last = None
                break
            except Exception as exc:  # noqa: BLE001
                _last = exc
                # Windows 上并行编译/杀软扫描可能短暂锁住 .pyc；重试即可
                if getattr(exc, "winerror", None) == 5 or "WinError 5" in str(exc):
                    _time.sleep(0.25 * (_try + 1))
                    continue
                break
        if _last is not None:
            bad.append((p.name, str(_last)[:120]))
    ck("all_modules_compile", not bad, bad[:3])

    key = ("contracts", "scheduler", "memory", "orchestrator", "dgtf_oracle",
           "route_selector", "output_scheduler", "audit_stages",
           "publication", "external_validation", "layer_state_machine",
           "evidence", "fact_flow", "quality_definition", "provenance")
    failed = []
    for name in key:
        try:
            _load_ported(name)
        except Exception as exc:  # noqa: BLE001
            failed.append((name, type(exc).__name__, str(exc)[:120]))
    ck("key_imports", not failed, failed[:3])

    # fidelity vs original package
    original_ok = True
    try:
        sys.path.insert(0, str(ROOT / "dgtf_engine"))
        orig_out = importlib.import_module("dgtf_v2.output_scheduler")
        orig_audit = importlib.import_module("dgtf_v2.audit_stages")
        orig_ext = importlib.import_module("dgtf_v2.external_validation")
        orig_contracts = importlib.import_module("dgtf_v2.contracts")
        orig_oracle = importlib.import_module("dgtf_v2.dgtf_oracle")
    except Exception as exc:  # noqa: BLE001
        original_ok = False
        ck("original_imports", False, "%s: %s" % (type(exc).__name__, exc))
    if original_ok:
        pack = _sample_pack()
        port_out = _load_ported("output_scheduler")
        ck("fidelity.output_scheduler",
           port_out.dispatch(pack, "hybrid") == orig_out.dispatch(pack, "hybrid"))
        port_audit = _load_ported("audit_stages")
        for fn in ("audit_pre_input", "audit_post_input", "audit_runtime",
                   "audit_pre_output"):
            ck("fidelity." + fn,
               getattr(port_audit, fn)(pack) == getattr(orig_audit, fn)(pack))
        port_ext = _load_ported("external_validation")
        ck("fidelity.external_deterministic",
           port_ext.deterministic(pack) == orig_ext.deterministic(pack))
        port_contracts = _load_ported("contracts")
        ck("fidelity.layer_contracts",
           sorted(port_contracts.LAYER_CONTRACTS) ==
           sorted(orig_contracts.LAYER_CONTRACTS))
        try:
            a = _load_ported("dgtf_oracle").DGTFOracle().choose_fused(dict(pack))
            b = orig_oracle.DGTFOracle().choose_fused(dict(pack))
            ck("fidelity.oracle_route",
               (a.get("route"), a.get("family"), a.get("action")) ==
               (b.get("route"), b.get("family"), b.get("action")))
        except Exception as exc:  # noqa: BLE001
            ck("fidelity.oracle_route", False, "%s: %s" % (type(exc).__name__, exc))

    eng = PORT / "engine" / "Meta-DGTF-V2.4.30.py"
    ck("engine.snapshot", eng.is_file() and "V2.4.30" in eng.read_text(
        encoding="utf-8", errors="replace")[:4000], str(eng.name))
    try:
        spec = importlib.util.spec_from_file_location("dgtf_port_engine_check",
                                                      str(eng))
        mod = importlib.util.module_from_spec(spec)
        sys.modules["dgtf_port_engine_check"] = mod
        spec.loader.exec_module(mod)
        ck("engine.importable", bool(getattr(mod, "DEFAULT_CONFIG", None)))
    except Exception as exc:  # noqa: BLE001
        ck("engine.importable", False, "%s: %s" % (type(exc).__name__,
                                                   str(exc)[:200]))
    ok = all(x["ok"] for x in checks)
    print("KERNEL PORT %s (%d checks)" % ("PASS" if ok else "FAIL", len(checks)))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())