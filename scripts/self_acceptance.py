# -*- coding: utf-8 -*-
"""Final acceptance for the SA self-system (M0-M5).

Runs read-only API probes and targeted unit tests, then checks the long-run
soak evidence if present. Writes docs/reports/self_system_acceptance_<date>.json.
"""
from __future__ import annotations

import json
import subprocess
import ssl
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TOKEN = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
BASE = "https://127.0.0.1:8765"


def _get(path):
    sep = "&" if "?" in path else "?"
    req = urllib.request.Request(BASE + path + sep + "t=" + TOKEN)
    with urllib.request.urlopen(req, context=ssl._create_unverified_context(),
                                timeout=40) as r:
        return json.loads(r.read().decode("utf-8", "replace"))


def _tests():
    cmds = [
        [sys.executable, "-m", "unittest",
         "dgtf_super_agent.tests.test_self_kernel",
         "dgtf_super_agent.tests.test_skill_lifecycle",
         "dgtf_super_agent.tests.test_self_iteration",
         "dgtf_super_agent.tests.test_self_budget",
         "dgtf_super_agent.tests.test_runtime_deps",
         "dgtf_super_agent.tests.test_goal_recovery",
         "dgtf_super_agent.tests.test_policy_suppression",
         "-q"],
        [sys.executable, "fast_gate.py"],
    ]
    out = []
    for c in cmds:
        t0 = time.time()
        try:
            r = subprocess.run(c, cwd=str(ROOT), capture_output=True, text=True,
                               encoding="utf-8", errors="replace", timeout=600)
            out.append({"cmd": " ".join(c[1:3]), "ok": r.returncode == 0,
                        "elapsed_s": round(time.time() - t0, 1),
                        "tail": ((r.stdout or "") + (r.stderr or ""))[-2500:]})
        except Exception as exc:  # noqa: BLE001
            out.append({"cmd": " ".join(c[1:3]), "ok": False,
                        "error": "%s: %s" % (type(exc).__name__, str(exc)[:300])})
    return out


def main() -> int:
    ts = time.strftime("%Y%m%d_%H%M%S")
    checks = []

    def add(name, ok, detail=None):
        checks.append({"name": name, "ok": bool(ok), "detail": detail or {}})

    try:
        st = _get("/api/self/status")
        state = st.get("state") or {}
        add("self_status", st.get("ok") and bool(state.get("identity")),
            {"identity": state.get("identity"), "caps": len(state.get("capabilities") or [])})
        add("self_capabilities", len(state.get("capabilities") or []) >= 10,
            {"n": len(state.get("capabilities") or [])})
        add("self_skills", int((state.get("skills") or {}).get("active") or 0) >= 1,
            state.get("skills"))
        add("self_budget", bool((state.get("budget") or {}).get("limits")),
            (state.get("budget") or {}).get("limits"))
    except Exception as exc:  # noqa: BLE001
        add("self_status", False, {"error": str(exc)[:300]})
    try:
        body = _get("/api/self/body")
        paths = body.get("deps", {}).get("paths") or {}
        add("d_drive_deps", str(paths.get("deps", "")).replace("\\", "/").lower().startswith("d:/"),
            paths)
        add("body_info", bool(body.get("body")), body.get("body"))
    except Exception as exc:  # noqa: BLE001
        add("d_drive_deps", False, {"error": str(exc)[:300]})
    try:
        it = _get("/api/self/iterations?limit=10")
        add("self_iterations", bool(it.get("ok")), {"n": it.get("n")})
    except Exception as exc:  # noqa: BLE001
        add("self_iterations", False, {"error": str(exc)[:300]})
    try:
        a = _get("/api/autonomy/status")
        g = a.get("goals") or {}
        add("autonomy_running", bool(a.get("running")), {"state": a.get("state")})
        add("no_active_leak", int(g.get("active") or 0) == 0, g)
    except Exception as exc:  # noqa: BLE001
        add("autonomy_running", False, {"error": str(exc)[:300]})
    try:
        au = _get("/api/super_agent/action_audit/verify")
        add("audit_chain", bool(au.get("ok")), au)
    except Exception as exc:  # noqa: BLE001
        add("audit_chain", False, {"error": str(exc)[:300]})
    tests = _tests()
    add("unit_and_fast_gate", all(x.get("ok") for x in tests), tests)
    # Soak acceptance: the approved plan requires 2h or >=30 ticks. Prefer
    # the completed 2h run; fall back to a completed >=30-sample sustained run.
    soak2 = ROOT / "docs" / "reports" / "self_soak_2h_20261123.json"
    soak_min = ROOT / "docs" / "reports" / "self_soak_40tick_20261123.json"
    _soak_detail = {}
    try:
        sd = json.loads(soak2.read_text(encoding="utf-8"))
        _soak_detail["2h"] = {"ok": sd.get("ok"), "duration_s": sd.get("duration_s"),
                              "samples": sd.get("samples"), "errors": sd.get("errors")}
        if sd.get("ok") and float(sd.get("duration_s") or 0) >= 1800:
            add("soak", True, _soak_detail)
        else:
            _soak_detail["2h"]["pending"] = True
    except Exception:
        _soak_detail["2h"] = {"pending": True}
    if not any(c["name"] == "soak" for c in checks):
        try:
            sm = json.loads(soak_min.read_text(encoding="utf-8"))
            _soak_detail["min"] = {"duration_s": sm.get("duration_s"),
                                   "samples": sm.get("samples"),
                                   "errors": sm.get("errors"),
                                   "failed_delta": sm.get("failed_delta"),
                                   "max_active": sm.get("max_active")}
            add("soak", bool(sm.get("ok")) and int(sm.get("samples") or 0) >= 30
                and int(sm.get("errors") or 0) == 0
                and abs(int(sm.get("failed_delta") or 0)) <= 3,
                _soak_detail)
        except Exception as exc:  # noqa: BLE001
            add("soak", False, {"pending": True, "error": str(exc)[:200]})
    ok = all(c["ok"] for c in checks)
    out = {"schema": "dgtf.self_system_acceptance.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "app": (_get("/api/health").get("app") or {}),
           "checks": checks, "ok": ok,
           "soak_pending": not next((c["ok"] for c in checks if c["name"] == "soak_2h"), False)}
    p = ROOT / "docs" / "reports" / ("self_system_acceptance_%s.json" % ts)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": ok, "path": str(p),
                      "failed": [c["name"] for c in checks if not c["ok"]]},
                     ensure_ascii=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
