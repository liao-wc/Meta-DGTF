# -*- coding: utf-8 -*-
"""Blocked goal: repair step then resume and complete."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "dgtf_memory" / "evals" / "work" / "goal_repair_artifact.txt"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_goals as ag
    ART.unlink(missing_ok=True)
    rel = "dgtf_memory/evals/work/goal_repair_artifact.txt"
    c = ag.create_goal("阻塞修复恢复", steps=[{
        "text": "用 write_file 写 %s，内容 WRONG_OK" % rel,
        "verify": "file_contains:%s::RIGHT_OK" % rel,
    }])
    gid = c["goal"]["id"]
    t0 = time.time()
    r1 = ag.run_goal_loop(gid, max_steps=2, retry=0)
    g1 = ag.get_goal(gid)["goal"]
    blocked = (g1.get("status") == "blocked" and bool(r1.get("blocked")))
    up = ag.update_step(
        gid, 0,
        text="用 write_file 写 %s，内容 RIGHT_OK" % rel,
        verify="file_contains:%s::RIGHT_OK" % rel)
    resumed = ag.resume_goal(gid)
    r2 = ag.run_goal_loop(gid, max_steps=3, retry=1)
    g2 = ag.get_goal(gid)["goal"]
    text = ART.read_text(encoding="utf-8") if ART.is_file() else ""
    ok = (blocked and bool(up.get("ok")) and bool(resumed.get("ok")) and
          g2.get("status") == "done" and "RIGHT_OK" in text and
          all(x.get("done") for x in g2.get("steps") or []))
    row = {"task": "goal_blocked_repair_resume", "ok": ok, "goal_id": gid,
           "blocked": blocked, "updated": up.get("ok"),
           "resumed": resumed.get("ok"), "final_status": g2.get("status"),
           "artifact": text[:200], "elapsed_s": round(time.time() - t0, 1),
           "before_status": g1.get("status"),
           "run2": {"ok": r2.get("ok"), "detail": r2.get("detail"),
                    "error": r2.get("error")}}
    out = {"schema": "dgtf.goal.repair.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "goal_repair_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
