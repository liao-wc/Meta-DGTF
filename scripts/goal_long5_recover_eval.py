# -*- coding: utf-8 -*-
"""Five-step goal: step3 blocked, repair, resume, finish."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "dgtf_memory" / "evals" / "work" / "goal5r_a.txt"
B = ROOT / "dgtf_memory" / "evals" / "work" / "goal5r_b.txt"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_goals as ag
    for p in (A, B):
        p.unlink(missing_ok=True)
    ra = "dgtf_memory/evals/work/goal5r_a.txt"
    rb = "dgtf_memory/evals/work/goal5r_b.txt"
    steps = [
        {"text": "用 write_file 写 %s，内容 STEP1" % ra,
         "verify": "file_contains:%s::STEP1" % ra},
        {"text": "用 append_file 在 %s 追加 STEP2" % ra,
         "verify": "file_contains:%s::STEP2" % ra},
        {"text": "用 write_file 写 %s，内容 WRONG" % rb,
         "verify": "file_contains:%s::STEP3" % rb},
        {"text": "用 append_file 在 %s 追加 STEP4" % rb,
         "verify": "file_contains:%s::STEP4" % rb},
        {"text": "用 read_file 读取 %s 并报告内容" % ra,
         "verify": "file_contains:%s::STEP1" % ra},
    ]
    c = ag.create_goal("五步骤失败恢复", steps=steps)
    gid = c["goal"]["id"]
    t0 = time.time()
    r1 = ag.run_goal_loop(gid, max_steps=5, retry=0)
    g1 = ag.get_goal(gid)["goal"]
    blocked = (g1.get("status") == "blocked" and
               sum(1 for x in g1.get("steps") or [] if x.get("done")) == 2)
    up = ag.update_step(gid, 2,
                        text="用 write_file 写 %s，内容 STEP3" % rb,
                        verify="file_contains:%s::STEP3" % rb)
    ag.resume_goal(gid)
    r2 = ag.run_goal_loop(gid, max_steps=5, retry=1)
    g2 = ag.get_goal(gid)["goal"]
    at = A.read_text(encoding="utf-8") if A.is_file() else ""
    bt = B.read_text(encoding="utf-8") if B.is_file() else ""
    ok = (blocked and bool(up.get("ok")) and g2.get("status") == "done" and
          sum(1 for x in g2.get("steps") or [] if x.get("done")) == 5 and
          "STEP1" in at and "STEP2" in at and
          "STEP3" in bt and "STEP4" in bt)
    row = {"task": "goal_long5_recover", "ok": ok, "goal_id": gid,
           "blocked_at_step2_done": blocked,
           "after_block_done": sum(1 for x in g1.get("steps") or []
                                   if x.get("done")),
           "final_status": g2.get("status"),
           "steps_done": sum(1 for x in g2.get("steps") or []
                             if x.get("done")),
           "a": at[:120], "b": bt[:120],
           "elapsed_s": round(time.time() - t0, 1),
           "run2": {"ok": r2.get("ok"), "detail": r2.get("detail")}}
    out = {"schema": "dgtf.goal.long5_recover.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "goal_long5_recover_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
