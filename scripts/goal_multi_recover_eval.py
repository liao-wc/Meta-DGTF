# -*- coding: utf-8 -*-
"""Five-step goal with two sequential blocked steps and repairs."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "dgtf_memory" / "evals" / "work" / "goal_mr_a.txt"
B = ROOT / "dgtf_memory" / "evals" / "work" / "goal_mr_b.txt"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_goals as ag
    for p in (A, B):
        p.unlink(missing_ok=True)
    ra = "dgtf_memory/evals/work/goal_mr_a.txt"
    rb = "dgtf_memory/evals/work/goal_mr_b.txt"
    steps = [
        {"text": "用 write_file 写 %s，内容 STEP1" % ra,
         "verify": "file_contains:%s::STEP1" % ra},
        {"text": "用 append_file 在 %s 追加 WRONG2" % ra,
         "verify": "file_contains:%s::STEP2" % ra},
        {"text": "用 write_file 写 %s，内容 STEP3" % rb,
         "verify": "file_contains:%s::STEP3" % rb},
        {"text": "用 append_file 在 %s 追加 WRONG4" % rb,
         "verify": "file_contains:%s::STEP4" % rb},
        {"text": "用 read_file 读取 %s 并报告内容" % ra,
         "verify": "file_contains:%s::STEP1" % ra},
    ]
    c = ag.create_goal("两段失败恢复", steps=steps)
    gid = c["goal"]["id"]
    t0 = time.time()
    ag.run_goal_loop(gid, max_steps=5, retry=0)
    g1 = ag.get_goal(gid)["goal"]
    d1 = sum(1 for x in g1.get("steps") or [] if x.get("done"))
    b1 = g1.get("status") == "blocked" and d1 == 1
    ag.update_step(gid, 1, text="用 append_file 在 %s 追加 STEP2" % ra,
                   verify="file_contains:%s::STEP2" % ra)
    ag.resume_goal(gid)
    ag.run_goal_loop(gid, max_steps=5, retry=0)
    g2 = ag.get_goal(gid)["goal"]
    d2 = sum(1 for x in g2.get("steps") or [] if x.get("done"))
    b2 = g2.get("status") == "blocked" and d2 == 3
    ag.update_step(gid, 3, text="用 append_file 在 %s 追加 STEP4" % rb,
                   verify="file_contains:%s::STEP4" % rb)
    ag.resume_goal(gid)
    r3 = ag.run_goal_loop(gid, max_steps=5, retry=1)
    g3 = ag.get_goal(gid)["goal"]
    d3 = sum(1 for x in g3.get("steps") or [] if x.get("done"))
    at = A.read_text(encoding="utf-8") if A.is_file() else ""
    bt = B.read_text(encoding="utf-8") if B.is_file() else ""
    ok = (b1 and b2 and g3.get("status") == "done" and d3 == 5 and
          "STEP1" in at and "STEP2" in at and
          "STEP3" in bt and "STEP4" in bt)
    row = {"task": "goal_multi_recover", "ok": ok, "goal_id": gid,
           "block1_done": d1, "block1_ok": b1,
           "block2_done": d2, "block2_ok": b2,
           "final_status": g3.get("status"), "final_done": d3,
           "a": at[:120], "b": bt[:120],
           "elapsed_s": round(time.time() - t0, 1),
           "run3": {"ok": r3.get("ok"), "detail": r3.get("detail")}}
    out = {"schema": "dgtf.goal.multi_recover.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "goal_multi_recover_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
