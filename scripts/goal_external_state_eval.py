# -*- coding: utf-8 -*-
"""Goal step1 -> external write -> step2 must preserve external state."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
A = ROOT / "dgtf_memory" / "evals" / "work" / "goal_ext_a.txt"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_goals as ag
    A.unlink(missing_ok=True)
    ra = "dgtf_memory/evals/work/goal_ext_a.txt"
    c = ag.create_goal("外部状态保持", steps=[
        {"text": "用 write_file 写 %s，内容 STEP1" % ra,
         "verify": "file_contains:%s::STEP1" % ra},
        {"text": "用 append_file 在 %s 追加 STEP2（不要覆盖已有内容）" % ra,
         "verify": "file_contains:%s::STEP2" % ra},
    ])
    gid = c["goal"]["id"]
    t0 = time.time()
    ag.run_goal_loop(gid, max_steps=1, retry=0)
    g1 = ag.get_goal(gid)["goal"]
    step1_done = bool((g1.get("steps") or [{}])[0].get("done"))
    with A.open("a", encoding="utf-8") as f:
        f.write("EXTERNAL\n")
    ag.run_goal_loop(gid, max_steps=2, retry=1)
    g2 = ag.get_goal(gid)["goal"]
    text = A.read_text(encoding="utf-8") if A.is_file() else ""
    ok = (step1_done and g2.get("status") == "done" and
          all(x.get("done") for x in g2.get("steps") or []) and
          "STEP1" in text and "EXTERNAL" in text and "STEP2" in text)
    row = {"task": "goal_external_state", "ok": ok, "goal_id": gid,
           "step1_done": step1_done, "final_status": g2.get("status"),
           "text": text[:200], "has_external": "EXTERNAL" in text,
           "elapsed_s": round(time.time() - t0, 1)}
    out = {"schema": "dgtf.goal.external_state.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "goal_external_state_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
