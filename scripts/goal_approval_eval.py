# -*- coding: utf-8 -*-
"""Goal approval gate: awaiting_approval -> approve -> execute -> done."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "dgtf_memory" / "evals" / "work" / "goal_approval_artifact.txt"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_goals as ag
    ART.unlink(missing_ok=True)
    rel = "dgtf_memory/evals/work/goal_approval_artifact.txt"
    c = ag.create_goal(
        "审批门恢复测试",
        steps=[{"text": "用 write_file 写 %s，内容 APPROVED_OK（发布前需审批）" % rel,
                "verify": "file_contains:%s::APPROVED_OK" % rel}])
    gid = c["goal"]["id"]
    t0 = time.time()
    r1 = ag.run_goal_loop(gid, max_steps=2, retry=1)
    g1 = ag.get_goal(gid)["goal"]
    awaiting = (g1.get("status") == "awaiting_approval" and
                r1.get("error") == "awaiting_approval")
    ap = ag.approve_step(gid, 0)
    r2 = ag.run_goal_loop(gid, max_steps=2, retry=1)
    g2 = ag.get_goal(gid)["goal"]
    text = ART.read_text(encoding="utf-8") if ART.is_file() else ""
    ok = (awaiting and bool(ap.get("ok")) and
          g2.get("status") == "done" and "APPROVED_OK" in text and
          all(x.get("done") for x in g2.get("steps") or []))
    row = {"task": "goal_approval_resume", "ok": ok, "goal_id": gid,
           "awaiting": awaiting, "approved": ap.get("ok"),
           "final_status": g2.get("status"),
           "artifact": text[:200],
           "elapsed_s": round(time.time() - t0, 1),
           "run1": {"error": r1.get("error"), "status": g1.get("status")},
           "run2": {"ok": r2.get("ok"), "detail": r2.get("detail"),
                    "error": r2.get("error")}}
    out = {"schema": "dgtf.goal.approval.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "goal_approval_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
