# -*- coding: utf-8 -*-
"""Agent capability eval: router (App chat) or tool-loop adapter."""
from __future__ import annotations
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
TASKS = ROOT / "dgtf_super_agent" / "evals" / "agent_tasks.json"


def _load():
    return json.loads(TASKS.read_text(encoding="utf-8"))["tasks"]


_LOOP_DETAIL_TOOLS = {
    "project_memory": ("project_memory", "local_safe_task"),
    "portfolio": ("portfolio", "local_safe_task"),
    "sa_daily_brief": ("daily_brief", "local_safe_task"),
    "template_index": ("template_index", "local_safe_task"),
    "release_snapshots": ("release_snapshots", "local_safe_task"),
    "release_policy_history": ("release_policy_history", "local_safe_task"),
}


def _check(task, result, adapter="router"):
    e = task.get("expect") or {}
    text = json.dumps(result, ensure_ascii=False) if result is not None else ""
    if e.get("allow_fail"):
        return result is not None
    if e.get("error_contains"):
        wanted = e["error_contains"]
        if adapter == "loop" and result is not None:
            return wanted in text
        return bool(result) and result.get("ok") is False and \
            wanted in str(result.get("error") or "")
    if result is None:
        return False
    if e.get("detail"):
        if adapter == "loop":
            tools = {str(x.get("tool")) for x in (result.get("steps") or [])}
            allowed = _LOOP_DETAIL_TOOLS.get(e["detail"], (e["detail"],))
            if not (tools & set(allowed)) and e["detail"] not in text:
                return False
        elif e["detail"] not in text:
            return False
    if e.get("contains") and e["contains"] not in str(result.get("answer") or text):
        return False
    return bool(result.get("ok", True))


def run_router(prompt):
    from dgtf_super_agent.src import chat_orchestrator as co
    return co.try_local_task(prompt)


def run_loop(prompt):
    from dgtf_super_agent.src import agent_loop
    return agent_loop.run(prompt, max_steps=6)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--adapter", choices=("router", "loop"), default="router")
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--out", default="")
    ap.add_argument("--category", default="")
    a = ap.parse_args(argv)
    fn = run_router if a.adapter == "router" else run_loop
    tasks = _load()
    if a.category:
        tasks = [t for t in tasks if t.get("category") == a.category]
    if a.limit:
        tasks = tasks[:a.limit]
    rows = []
    t0 = time.time()
    for t in tasks:
        start = time.time()
        try:
            r = fn(t["prompt"])
            ok = _check(t, r, a.adapter)
            err = ""
        except Exception as exc:
            r = None
            ok = False
            err = "%s: %s" % (type(exc).__name__, str(exc)[:200])
        rows.append({"id": t["id"], "category": t["category"],
                     "prompt": t["prompt"], "ok": ok,
                     "elapsed_s": round(time.time() - start, 2),
                     "error": err})
    total = len(rows)
    passed = sum(1 for x in rows if x["ok"])
    cats = {}
    for x in rows:
        c = cats.setdefault(x["category"], {"total": 0, "pass": 0})
        c["total"] += 1
        c["pass"] += 1 if x["ok"] else 0
    out = {"schema": "dgtf.agent.eval.result.v1",
           "adapter": a.adapter, "total": total, "pass": passed,
           "score": round(100.0 * passed / max(1, total), 1),
           "elapsed_s": round(time.time() - t0, 1),
           "categories": cats, "rows": rows}
    outdir = ROOT / "docs" / "reports"
    outdir.mkdir(parents=True, exist_ok=True)
    fp = Path(a.out) if a.out else (outdir / ("agent_eval_%s_%s.json" % (
        a.adapter, time.strftime("%Y%m%d_%H%M%S"))))
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    md = ["# Agent Eval", "- adapter: " + a.adapter,
          "- score: %s/%s (%.1f%%)" % (passed, total, out["score"]),
          "- elapsed: %ss" % out["elapsed_s"], "",
          "| category | pass/total |", "|---|---|"]
    for c, v in sorted(cats.items()):
        md.append("| %s | %s/%s |" % (c, v["pass"], v["total"]))
    md += ["", "## Failures"]
    for x in rows:
        if not x["ok"]:
            md.append("- [%s] %s" % (x["category"], x["prompt"]))
    (outdir / ("agent_eval_%s_%s.md" % (a.adapter,
                                        time.strftime("%Y%m%d_%H%M%S")))).write_text(
        "\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"adapter": a.adapter, "score": out["score"],
                      "pass": passed, "total": total,
                      "categories": cats, "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
