# -*- coding: utf-8 -*-
"""Multi-agent 4-subtask scaling eval with local vision tools."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    q = ("用 vision_ground 分别定位四个目标并报告中心坐标："
         "buttons.png 的 Submit、buttons.png 的 Cancel、"
         "icons.png 的红色圆形、icons.png 的绿色三角形。"
         "最后用一句话汇总四个坐标。")
    t0 = time.time()
    d = al.multi_agent_run(q, max_subtasks=4)
    answer = str(d.get("answer") or "")
    low = answer.lower()
    subs = d.get("subtasks") or []
    ok = (bool(d.get("ok")) and len(subs) >= 3 and
          "submit" in low and "cancel" in low and
          ("red" in low or "红" in answer) and
          ("triangle" in low or "三角" in answer))
    row = {"task": "multi_agent_4sub_vision", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "subtask_count": d.get("subtask_count"),
           "step_count": d.get("step_count"),
           "answer": answer[:1500],
           "subtasks": [{"task": str(x.get("task"))[:120],
                         "ok": x.get("ok"), "critic_ok": x.get("critic_ok"),
                         "retried": x.get("retried"),
                         "answer": str(x.get("answer"))[:250]}
                        for x in subs]}
    out = {"schema": "dgtf.multi_agent.scaling.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "multi_agent_4sub_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
