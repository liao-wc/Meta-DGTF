# -*- coding: utf-8 -*-
"""SA self-upgrade runner: verify capability -> test -> evolve -> record.

Run by SA itself through the terminal tool. It is intentionally mechanical and
fail-closed: if the code capability or tests are missing, it does not bump.
"""
from __future__ import annotations
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_super_agent.src import evolution  # noqa: E402
from dgtf_engine.sa.arch import action_governor as ag  # noqa: E402

OUT = ROOT / "dgtf_memory" / "evolution" / "upgrade_run.json"
STEP = []

def _step(name: str, ok: bool, detail="") -> bool:
    STEP.append({"name": name, "ok": bool(ok), "detail": str(detail)[:500]})
    return bool(ok)

def main() -> int:
    # 1) capability: planner repair retry present
    text = (ROOT / "dgtf_super_agent" / "src" / "dgtf_arch" /
            "action_governor.py").read_text(encoding="utf-8")
    cap = "__planner_retried" not in text and "_planner_retried" in text         and "planner_repair" in text
    _step("capability_planner_repair", cap,
          "planner repair retry code present" if cap else "missing")
    # 2) real tests
    try:
        p = subprocess.run(
            [sys.executable, "-m", "pytest",
             "dgtf_super_agent/tests/test_action_governor.py",
             "dgtf_super_agent/tests/test_tool_playbook_coverage.py", "-q"],
            cwd=str(ROOT), capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=180)
        tests_ok = p.returncode == 0
        tail = (p.stdout or "")[-300:]
    except Exception as exc:  # noqa: BLE001
        tests_ok, tail = False, "%s: %s" % (type(exc).__name__, exc)
    _step("pytest_targeted", tests_ok, tail)
    if not cap or not tests_ok:
        out = {"ok": False, "steps": STEP, "ts": time.time()}
        OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                       encoding="utf-8")
        print(json.dumps(out, ensure_ascii=False)[:1500])
        return 1
    # 3) evolve (gate included, rollback on failure)
    ev = evolution.evolve(apply=True)
    _step("evolution_apply", bool(ev.get("ok")),
          "generation=%s" % ev.get("generation"))
    # 4) audit + record
    try:
        ag._audit({"event": "self_upgrade_run", "ok": bool(ev.get("ok")),
                   "generation": ev.get("generation"),
                   "steps": [{"name": s["name"], "ok": s["ok"]}
                             for s in STEP]})
    except Exception:  # noqa: BLE001
        pass
    out = {"ok": bool(ev.get("ok")), "generation": ev.get("generation"),
           "previous_generation": ev.get("previous_generation"),
           "rolled_back": ev.get("rolled_back"),
           "steps": STEP, "ts": time.time(),
           "evidence": str(OUT)}
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("ok", "generation",
                                         "previous_generation",
                                         "rolled_back")},
                     ensure_ascii=False))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
