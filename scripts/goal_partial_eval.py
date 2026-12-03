# -*- coding: utf-8 -*-
"""Partial completion: step1 done, step2 blocked, repair step2, resume."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "dgtf_memory" / "evals" / "work" / "goal_partial_a.txt"
B = ROOT / "dgtf_memory" / "evals" / "work" / "goal_partial_b.txt"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_goals as ag
    for p in (A, B):
        p.unlink(missing_ok=True)
    ra = "dgtf_memory/evals/work/goal_partial_a.txt"
    rb = "dgtf_memory/evals/work/goal_partial_b.txt"
    c = ag.create_goal("部分完成恢复", steps=[
        {"text": "用 write_file 写 %s，内容 PART_A_OK" % ra,
         "verify": "file_contains:%s::PART_A_OK" % ra},
        {"text": "用 write_file 写 %s，内容 PART_WRONG" % rb,
         "verify": "file_contains:%s::PART_B_OK" % rb},
    ])
    gid = c["goal"]["id"]
    t0 = time.time()
    r1 = ag.run_goal_loop(gid, max_steps=3, retry=0)
    g1 = ag.get_goal(gid)["goal"]
    s1 = g1["steps"][0]
    s2 = g1["steps"][1]
    partial = (g1["status"] == "blocked" and s1["done"] and not s2["done"])
    up = ag.update_step(gid, 1,
                        text="用 write_file 写 %s，内容 PART_B_OK" % rb,
                        verify="file_contains:%s::PART_B_OK" % rb)
    ag.resume_goal(gid)
    r2 = ag.run_goal_loop(gid, max_steps=3, retry=1)
    g2 = ag.get_goal(gid)["goal"]
    a_text = A.read_text(encoding="utf-8") if A.is_file() else ""
    b_text = B.read_text(encoding="utf-8") if B.is_file() else ""
    ok = (partial and bool(up.get("ok")) and g2["status"] == "done" and
          all(x["done"] for x in g2["steps"]) and
          "PART_A_OK" in a_text and "PART_B_OK" in b_text)
    row = {"task": "goal_partial_block_resume", "ok": ok, "goal_id": gid,
           "partial_blocked": partial, "step1_done_after_block": s1["done"],
           "step2_done_after_block": s2["done"],
           "updated": up.get("ok"), "final_status": g2["status"],
           "a": a_text[:100], "b": b_text[:100],
           "elapsed_s": round(time.time() - t0, 1),
           "run2": {"ok": r2.get("ok"), "detail": r2.get("detail")}}
    out = {"schema": "dgtf.goal.partial.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "goal_partial_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
