# -*- coding: utf-8 -*-
"""Five-step long-horizon goal across two files."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "dgtf_memory" / "evals" / "work" / "goal5_a.txt"
B = ROOT / "dgtf_memory" / "evals" / "work" / "goal5_b.txt"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_goals as ag
    for p in (A, B):
        p.unlink(missing_ok=True)
    ra = "dgtf_memory/evals/work/goal5_a.txt"
    rb = "dgtf_memory/evals/work/goal5_b.txt"
    steps = [
        {"text": "用 write_file 写 %s，内容 STEP1" % ra,
         "verify": "file_contains:%s::STEP1" % ra},
        {"text": "用 append_file 在 %s 追加 STEP2" % ra,
         "verify": "file_contains:%s::STEP2" % ra},
        {"text": "用 write_file 写 %s，内容 STEP3" % rb,
         "verify": "file_contains:%s::STEP3" % rb},
        {"text": "用 append_file 在 %s 追加 STEP4" % rb,
         "verify": "file_contains:%s::STEP4" % rb},
        {"text": "用 read_file 读取 %s 并报告内容" % ra,
         "verify": "file_contains:%s::STEP1" % ra},
    ]
    c = ag.create_goal("五步骤文件目标", steps=steps)
    gid = c["goal"]["id"]
    t0 = time.time()
    r = ag.run_goal_loop(gid, max_steps=6, retry=1)
    g = ag.get_goal(gid)["goal"]
    at = A.read_text(encoding="utf-8") if A.is_file() else ""
    bt = B.read_text(encoding="utf-8") if B.is_file() else ""
    ok = (g.get("status") == "done" and
          all(x.get("done") for x in g.get("steps") or []) and
          "STEP1" in at and "STEP2" in at and
          "STEP3" in bt and "STEP4" in bt)
    row = {"task": "goal_long_5steps", "ok": ok, "goal_id": gid,
           "status": g.get("status"),
           "steps_done": sum(1 for x in g.get("steps") or [] if x.get("done")),
           "steps_total": len(g.get("steps") or []),
           "a": at[:120], "b": bt[:120],
           "elapsed_s": round(time.time() - t0, 1),
           "run": {"ok": r.get("ok"), "detail": r.get("detail")}}
    out = {"schema": "dgtf.goal.long5.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "goal_long5_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
