# -*- coding: utf-8 -*-
"""Multi-agent eval with critic retry using local vision tool."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    q = ("用 vision_ground 分别定位 "
         "dgtf_memory/evals/vision_tasks/buttons.png 中的 Submit 与 Cancel，"
         "报告两个 bbox 的中心坐标，最后合并成一句话。")
    t0 = time.time()
    d = al.multi_agent_run(q, max_subtasks=2)
    answer = str(d.get("answer") or "")
    subs = d.get("subtasks") or []
    ok = (bool(d.get("ok")) and len(subs) >= 1 and
          "submit" in answer.lower() and "cancel" in answer.lower())
    row = {"task": "multi_agent_vision_grounding", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "subtask_count": d.get("subtask_count"),
           "step_count": d.get("step_count"),
           "answer": answer[:1200],
           "subtasks": [{"task": x.get("task"), "ok": x.get("ok"),
                         "critic_ok": x.get("critic_ok"),
                         "retried": x.get("retried"),
                         "answer": str(x.get("answer"))[:300]}
                        for x in subs]}
    out = {"schema": "dgtf.multi_agent.eval.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "multi_agent_eval_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
