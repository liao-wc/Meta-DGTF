# -*- coding: utf-8 -*-
"""Three-step long-horizon goal with file artifact verifiers."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ART = ROOT / "dgtf_memory" / "evals" / "work" / "goal_long_artifact.txt"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_goals as ag
    ART.unlink(missing_ok=True)
    rel = "dgtf_memory/evals/work/goal_long_artifact.txt"
    steps = [
        {"text": "用 write_file 写 %s，内容只写第一行 GOAL_LONG_OK" % rel,
         "verify": "file_contains:%s::GOAL_LONG_OK" % rel},
        {"text": "用 append_file 在 %s 追加第二行 STEP2_OK" % rel,
         "verify": "file_contains:%s::STEP2_OK" % rel},
        {"text": "用 read_file 读取 %s 并报告文件内容" % rel,
         "verify": "file_contains:%s::STEP2_OK" % rel},
    ]
    c = ag.create_goal("三步骤文件目标", steps=steps,
                       notes="long horizon file artifact test")
    gid = c["goal"]["id"]
    t0 = time.time()
    r = ag.run_goal_loop(gid, max_steps=8, retry=1)
    g = ag.get_goal(gid)["goal"]
    text = ART.read_text(encoding="utf-8") if ART.is_file() else ""
    ok = (g.get("status") == "done" and
          all(x.get("done") for x in g.get("steps") or []) and
          "GOAL_LONG_OK" in text and "STEP2_OK" in text)
    row = {"task": "goal_long_3steps", "ok": ok,
           "goal_id": gid, "status": g.get("status"),
           "steps_done": sum(1 for x in g.get("steps") or [] if x.get("done")),
           "steps_total": len(g.get("steps") or []),
           "elapsed_s": round(time.time() - t0, 1),
           "run": {k: r.get(k) for k in ("ok", "status", "error", "attempts")},
           "artifact": text[:300]}
    out = {"schema": "dgtf.goal.long.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "goal_long_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
