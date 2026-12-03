# -*- coding: utf-8 -*-
"""Reproducible bugfix engineering drill: seed a failing test, let
agent_loop fix it with sandboxed tools, then verify pytest passes."""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

BUG = "def add(a, b):\n    return a - b\n"
TEST = "from calc import add\n\ndef test_add():\n    assert add(2, 3) == 5\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", action="store_true",
                    help="actually call the LLM agent")
    ap.add_argument("--max-steps", type=int, default=8)
    a = ap.parse_args(argv)
    from dgtf_engine.sa import agent_loop as al
    w = al._exec_tool("write_file", {"path": "bugfix/calc.py", "content": BUG})
    t = al._exec_tool("write_file", {"path": "bugfix/test_calc.py",
                                     "content": TEST})
    before = al._exec_tool("run_tests", {"path": "bugfix"})
    if a.run:
        q = ("修复 dgtf_memory/evals/work/bugfix 中的 bug，让 pytest 通过。"
             "可以读文件、写文件、运行测试。")
        r = al.run(q, max_steps=a.max_steps, deadline_s=180)
        after = al._exec_tool("run_tests", {"path": "bugfix"})
        out = {"schema": "dgtf.engineering.bugfix_drill.v1",
               "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
               "seeded": [w.get("ok"), t.get("ok")],
               "before_ok": before.get("ok"),
               "agent_ok": r.get("ok"),
               "steps": [{"tool": s.get("tool"), "args": s.get("args")}
                         for s in (r.get("steps") or [])],
               "answer": str(r.get("answer") or "")[:1500],
               "after_ok": after.get("ok"),
               "returncode": after.get("returncode")}
        (ROOT / "docs" / "reports").mkdir(parents=True, exist_ok=True)
        fp = ROOT / "docs" / "reports" / (
            "engineering_bugfix_drill_" + time.strftime("%Y%m%d_%H%M%S")
            + ".json")
        fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                      encoding="utf-8")
        print(json.dumps({"ok": out["after_ok"], "steps": len(out["steps"]),
                          "out": str(fp)}, ensure_ascii=False))
        return 0 if (r.get("ok") and after.get("ok")) else 1
    print(json.dumps({"seeded": True, "before_ok": before.get("ok")},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
