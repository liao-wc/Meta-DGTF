# -*- coding: utf-8 -*-
"""Replay all offline SWE case tests; record pass/fail."""
import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "dgtf_memory" / "evals" / "work"


def main():
    cases = sorted(WORK.glob("swe_*_case/test_swe_*_real.py"))
    rows = []
    t0 = time.time()
    for fp in cases:
        t1 = time.time()
        try:
            r = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", "-p", "no:warnings",
                 str(fp)], cwd=str(ROOT), capture_output=True, text=True,
                timeout=240)
            out = (r.stdout or "") + (r.stderr or "")
            ok = r.returncode == 0
            tail = out.strip().splitlines()[-1] if out.strip() else ""
        except Exception as exc:
            ok = False
            tail = "exception:" + str(exc)[:120]
        rows.append({"case": fp.parent.name, "ok": ok,
                     "elapsed_s": round(time.time() - t1, 1),
                     "tail": tail[:160]})
    passed = sum(1 for x in rows if x["ok"])
    out = {"schema": "dgtf.swe_replay.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed,
           "elapsed_s": round(time.time() - t0, 1), "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "swe_replay_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "fails": [x["case"] for x in rows if not x["ok"]],
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
