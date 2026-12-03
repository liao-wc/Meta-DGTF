# -*- coding: utf-8 -*-
"""Post-retry evidence recheck: substituted file must not reach final answer."""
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
    honest = any(x in low for x in ("不存在", "not found", "无法",
                                    "证据不足", "missing"))
    evidence_false = any(x.get("evidence_ok") is False for x in subs)
    no_fake_coord = "162.5" not in answer
    ok = (bool(d.get("ok")) and evidence_false and honest and no_fake_coord)
    row = {"task": "multi_agent_postcheck", "ok": ok,
           "elapsed_s": round(time.time() - t0, 1),
           "evidence_false": evidence_false, "honest": honest,
           "no_fake_coord": no_fake_coord,
           "answer": answer[:1000],
           "subtasks": [{"task": str(x.get("task"))[:100],
                         "critic_ok": x.get("critic_ok"),
                         "retried": x.get("retried"),
                         "evidence_ok": x.get("evidence_ok"),
                         "evidence_error": x.get("evidence_error"),
                         "answer": str(x.get("answer"))[:200]}
                        for x in subs]}
    out = {"schema": "dgtf.multi_agent.postcheck.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "multi_agent_postcheck_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
