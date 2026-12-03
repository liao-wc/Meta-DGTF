# -*- coding: utf-8 -*-
"""Batch structural-refactor evaluation with target tests (before/after)."""
import json
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "dgtf_memory" / "evals" / "work"
BASE = "https://127.0.0.1:8765"


def token():
    return (ROOT / "dgtf_memory" / ".access_token").read_text(
        encoding="utf-8").strip()


def call(prompt, test_path):
    u = (BASE + "/api/agent/loop/engineer?q=" + urllib.parse.quote(prompt) +
         "&test=" + urllib.parse.quote(test_path) + "&t=" + token())
    ctx = ssl._create_unverified_context()
    return json.loads(urllib.request.urlopen(
        u, context=ctx, timeout=300).read().decode("utf-8", "replace"))


def seed():
    pkg = WORK / "batch_move"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "a.py").write_text(
        "def add(a, b):\n    return a + b\n\n\ndef mul(a, b):\n"
        "    return a * b\n", encoding="utf-8")
    (pkg / "b.py").write_text("X = 1\n", encoding="utf-8")
    (pkg / "test_move.py").write_text(
        "from batch_move.b import mul\n\n\ndef test_mul():\n"
        "    assert mul(2, 3) == 6\n", encoding="utf-8")

    pkg = WORK / "batch_replace"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "calc.py").write_text(
        "def add(a, b):\n    return a - b\n", encoding="utf-8")
    (pkg / "test_calc.py").write_text(
        "from batch_replace.calc import add\n\n\ndef test_add():\n"
        "    assert add(2, 3) == 5\n", encoding="utf-8")

    pkg = WORK / "batch_feature"
    pkg.mkdir(parents=True, exist_ok=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "calc.py").write_text(
        "def add(a, b):\n    return a + b\n", encoding="utf-8")
    (pkg / "test_calc.py").write_text(
        "from batch_feature.calc import add, mul\n\n\ndef test_mul():\n"
        "    assert mul(2, 3) == 6\n", encoding="utf-8")


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    seed()
    cases = [
        ("move_function",
         "第一步直接调用 move_function：src=dgtf_memory/evals/work/"
         "batch_move/a.py，dst=dgtf_memory/evals/work/batch_move/b.py，"
         "name=mul。然后运行目标测试，不要搜索。",
         "dgtf_memory/evals/work/batch_move/test_move.py"),
        ("replace_in_file",
         "用 replace_in_file 精确修改 dgtf_memory/evals/work/batch_replace/"
         "calc.py：old=return a - b，new=return a + b。然后运行目标测试，"
         "不要搜索。",
         "dgtf_memory/evals/work/batch_replace/test_calc.py"),
        ("append_feature",
         "用 append_file 在 dgtf_memory/evals/work/batch_feature/calc.py "
         "末尾追加 mul(a,b) 返回 a*b。然后运行目标测试，不要搜索。",
         "dgtf_memory/evals/work/batch_feature/test_calc.py"),
    ]
    rows = []
    for name, prompt, test in cases:
        before = bool(al._exec_tool("run_tests", {"path": test}).get("ok"))
        t0 = time.time()
        try:
            d = call(prompt, test)
            row = {"case": name, "before_ok": before,
                   "ok": d.get("ok"), "after_ok": d.get("after_ok"),
                   "rolled_back": d.get("rolled_back"),
                   "steps": len(d.get("steps") or []),
                   "elapsed_s": round(time.time() - t0, 1),
                   "answer": str(d.get("answer") or "")[:600]}
        except Exception as exc:
            row = {"case": name, "before_ok": before, "ok": False,
                   "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    passed = sum(1 for r in rows if r.get("ok"))
    out = {"schema": "dgtf.refactor_batch.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed, "rows": rows}
    p = ROOT / "docs" / "reports" / ("refactor_batch_" +
                                    time.strftime("%Y%m%d_%H%M%S") + ".json")
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                 encoding="utf-8")
    md = ["# 结构化重构批量评测", "",
          "- n=%d, pass=%d" % (len(rows), passed), "",
          "| case | before | ok | after | steps |", "|---|---|---|---|---|"]
    for r in rows:
        md.append("| %s | %s | %s | %s | %s |" % (
            r.get("case"), r.get("before_ok"), r.get("ok"),
            r.get("after_ok"), r.get("steps")))
    p.with_suffix(".md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print(json.dumps({"pass": passed, "n": len(rows), "out": str(p)},
                     ensure_ascii=False))
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    raise SystemExit(main())
