# -*- coding: utf-8 -*-
"""Acceptance: agent<->backend mutual supervision records and guard verdict."""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import mutual_watch as mw  # noqa: E402

# 1) Agent checks backend and writes signed receipt.
p = subprocess.run([sys.executable, "-u", str(ROOT / "scripts" /
                                          "mutual_checkin.py")],
                   cwd=str(ROOT), capture_output=True, text=True,
                   encoding="utf-8", errors="replace", timeout=120)
try:
    agent_report = json.loads(p.stdout.strip().splitlines()[-1])
except Exception:
    agent_report = {"ok": False, "raw": (p.stdout or "")[-800:]}
# 2) Backend signed receipt must verify.
bok, brec, berr = mw.read_verified("backend")
# 3) Guard must have verified the agent receipt. Guard writes a preliminary
# heartbeat before the full one; wait for the full agent_supervision field.
hb = {}
end = time.time() + 60
while time.time() < end:
    try:
        hb = json.loads((ROOT / "dgtf_memory" / "autonomy" /
                         "guardian_heartbeat.json").read_text(encoding="utf-8"))
    except Exception:
        hb = {}
    _sup = hb.get("agent_supervision") or {}
    if _sup.get("ok"):
        break
    time.sleep(2)
sup = hb.get("agent_supervision") or {}
out = {"ok": bool(agent_report.get("ok")) and bool(bok)
       and bool(brec.get("backend", {}).get("ok"))
       and bool(sup.get("ok")) and sup.get("error") == "",
       "agent_report_ok": bool(agent_report.get("ok")),
       "agent_checks": agent_report.get("checks"),
       "backend_record_ok": bool(bok), "backend_error": berr,
       "guard_agent_supervision": sup,
       "guard_ticks": hb.get("ticks")}
(ROOT / "docs" / "reports" /
 "mutual_supervision_acceptance_20261129.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({k: out[k] for k in ("ok", "agent_report_ok",
                                     "backend_record_ok")},
                 ensure_ascii=False))
raise SystemExit(0 if out["ok"] else 1)
