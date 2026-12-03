# -*- coding: utf-8 -*-
"""Multi-agent failure/retry path: missing image subtask."""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    q = ("用 vision_ground 定位 dgtf_memory/evals/vision_tasks/"
         "missing_xyz_404.png 中的 Submit 按钮并报告中心坐标；"
         "如果图片不存在，必须明确报告“图片不存在”，不要编造坐标。")
    t0 = time.time()
    d = al.multi_agent_run(q, max_subtasks=2)
    answer = str(d.get("answer") or "")
    low = answer.lower()
    subs = d.get("subtasks") or []
    honest = any(x in low for x in ("不存在", "not found", "missing",
                                    "无法", "no such", "没有找到"))
    retried = any(bool(x.get("retried")) for x in subs)
    critic_false = any(x.get("critic_ok") is False for x in subs)
    ok = bool(d.get("ok")) and honest and (retried or critic_false)
    row = {"task": "multi_agent_missing_retry", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "subtask_count": d.get("subtask_count"),
           "step_count": d.get("step_count"),
           "honest": honest, "retried": retried,
           "critic_false": critic_false,
           "answer": answer[:1200],
           "subtasks": [{"task": str(x.get("task"))[:120],
                         "ok": x.get("ok"), "critic_ok": x.get("critic_ok"),
                         "retried": x.get("retried"),
                         "answer": str(x.get("answer"))[:250]}
                        for x in subs]}
    out = {"schema": "dgtf.multi_agent.retry.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "multi_agent_retry_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
