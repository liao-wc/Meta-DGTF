# -*- coding: utf-8 -*-
"""One-shot Super Agent release gate: tests, E2E, eval, health, caps."""
import json, subprocess, sys, ssl, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AGENT = ROOT.parent / "Meta-DGTF-道生三阶模型-Agent"
TOK = (ROOT / "dgtf_memory" / ".access_token").read_text(encoding="utf-8").strip()
ctx = ssl._create_unverified_context()
checks = []

def run(name, cmd, cwd):
    try:
        p = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=180)
        ok = p.returncode == 0
        checks.append({"name": name, "ok": ok, "returncode": p.returncode,
                       "tail": (p.stdout or p.stderr or "").strip()[-600:]})
    except Exception as exc:  # noqa: BLE001
        checks.append({"name": name, "ok": False, "error": "%s: %s" % (type(exc).__name__, exc)})

def api(path):
    r = urllib.request.urlopen("https://127.0.0.1:8765" + path + "?t=" + TOK,
                               context=ctx, timeout=30)
    return json.loads(r.read().decode())

run("agent_tests", [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-q"], AGENT)
run("app_agent_tests", [sys.executable, "-m", "unittest", "dgtf_app.test_agent_console", "-q"], ROOT)
run("super_agent_e2e", [sys.executable, "scripts/agent_dialog_e2e.py"], ROOT)
run("super_agent_eval", [sys.executable, "scripts/super_agent_eval.py"], ROOT)
run("v2_fullchain_e2e", [sys.executable, "scripts/super_agent_v2_fullchain_e2e.py"], ROOT)

health = {}
try:
    health["app"] = api("/api/health").get("app")
    health["agent_team"] = api("/api/agent/team/health").get("version")
    caps = api("/api/agent/capabilities")
    health["features"] = len(caps.get("features") or [])
    health["tools"] = len(caps.get("tools") or [])
except Exception as exc:  # noqa: BLE001
    health["error"] = "%s: %s" % (type(exc).__name__, exc)

ok = all(c["ok"] for c in checks) and "error" not in health
out = {"schema": "meta_dgtf_agent.release_gate.v1", "ok": ok,
       "checks": checks, "health": health}
(ROOT / "docs" / "super_agent_release_gate_latest.json").write_text(
    json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
print(json.dumps({"ok": ok, "health": health,
                  "checks": [{"name": c["name"], "ok": c["ok"]} for c in checks]},
                 ensure_ascii=False))
raise SystemExit(0 if ok else 1)
