# -*- coding: utf-8 -*-
"""Agent-side mutual supervision: verify backend, then sign agent receipt."""
from __future__ import annotations
import json, ssl, sys, time, urllib.request
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import mutual_watch as mw  # noqa: E402
from dgtf_engine.sa.arch import action_governor as ag  # noqa: E402

def get(path: str):
    t = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
    ctx = ssl._create_unverified_context()
    with urllib.request.urlopen("https://127.0.0.1:8765" + path + "?t=" + t,
                                context=ctx, timeout=20) as r:
        return json.loads(r.read().decode("utf-8", "replace"))

def main() -> int:
    checks = {}
    try:
        health = get("/api/health")
        checks["app_health"] = bool(health.get("ok"))
        checks["warnings"] = health.get("warnings") or []
    except Exception as exc:  # noqa: BLE001
        health, checks["app_health"] = {}, False
        checks["app_error"] = "%s: %s" % (type(exc).__name__, exc)
    try:
        st = get("/api/autonomy/status")
        checks["autonomy_state"] = st.get("state") or st.get("running")
    except Exception as exc:  # noqa: BLE001
        checks["autonomy_error"] = type(exc).__name__
    try:
        audit = ag.verify_audit()
        checks["audit_ok"] = bool(audit.get("ok"))
        checks["audit_rows"] = audit.get("rows")
    except Exception:  # noqa: BLE001
        checks["audit_ok"] = False
    try:
        pb = ag.playbook_stats()
        checks["preflight_total"] = pb.get("preflight_total")
        checks["preflight_rejected"] = pb.get("rejected")
    except Exception:  # noqa: BLE001
        checks["preflight_error"] = True
    try:
        hb = json.loads((ROOT / "dgtf_memory" / "autonomy" /
                         "daemon_heartbeat.json").read_text(encoding="utf-8"))
        checks["daemon_ticks"] = hb.get("ticks")
        checks["daemon_age_s"] = round(time.time() - float(hb.get("ts") or 0), 1)
        checks["daemon_ok"] = checks["daemon_age_s"] < 180
    except Exception:  # noqa: BLE001
        checks["daemon_ok"] = False
    bok, brec, berr = mw.read_verified("backend")
    backend_ok = bool(bok and (brec.get("backend") or {}).get("ok"))
    payload = {"agent_id": "lead",
               "backend": {"ok": backend_ok,
                           "checks": checks,
                           "backend_record_ok": bok,
                           "backend_error": berr,
                           "backend_age_s": (
                               round(time.time() - float(brec.get("ts") or 0), 1)
                               if brec else None)},
               "verified_at": time.time()}
    p = mw.write_signed("agent", payload)
    out = {"ok": bool(backend_ok and checks.get("app_health")
                      and checks.get("audit_ok") and checks.get("daemon_ok")),
           "agent_id": "lead", "path": str(p),
           "backend_record": {"ok": bok, "error": berr},
           "checks": checks}
    (ROOT / "docs" / "reports" / "mutual_agent_checkin_20261129.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False)[:2000])
    return 0 if out["ok"] else 1

if __name__ == "__main__":
    raise SystemExit(main())
