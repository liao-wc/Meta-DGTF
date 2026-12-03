# -*- coding: utf-8 -*-
"""10-case structural refactor eval with target-test before/after."""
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


def w(path, text):
    p = WORK / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def seed_move(name, func, body, expected):
    pkg = "batch10_" + name
    w(pkg + "/__init__.py", "")
    w(pkg + "/a.py", "def %s(a, b):\n    return %s\n\n\ndef other():\n"
      "    return 1\n" % (func, body))
    w(pkg + "/b.py", "X = 0\n")
    test = "from %s.b import %s\n\n\ndef test_%s():\n    assert %s(2, 3) == %d\n" % (
        pkg, func, func, func, expected)
    w("test_%s.py" % pkg, test)
    prompt = ("第一步直接调用 move_function：src=dgtf_memory/evals/work/%s/a.py，"
              "dst=dgtf_memory/evals/work/%s/b.py，name=%s。然后运行目标测试，"
              "不要搜索。" % (pkg, pkg, func))
    return name, prompt, "dgtf_memory/evals/work/test_%s.py" % pkg


def seed_replace(name, path, old, new, expected_expr):
    pkg = "batch10_" + name
    w(pkg + "/__init__.py", "")
    w(pkg + "/" + path, "def calc(a, b):\n    return %s\n" % old)
    w("test_%s.py" % pkg,
      "from %s.%s import calc\n\n\ndef test_calc():\n    assert calc(4, 2) == %s\n"
      % (pkg, path[:-3], expected_expr))
    prompt = ("用 replace_in_file 精确修改 dgtf_memory/evals/work/%s/%s："
              "old=%s，new=%s。然后运行目标测试，不要搜索。"
              % (pkg, path, old, new))
    return name, prompt, "dgtf_memory/evals/work/test_%s.py" % pkg


def seed_append(name, func, body, expected):
    pkg = "batch10_" + name
    w(pkg + "/__init__.py", "")
    w(pkg + "/calc.py", "def add(a, b):\n    return a + b\n")
    w("test_%s.py" % pkg,
      "from %s.calc import %s\n\n\ndef test_%s():\n    assert %s(4, 2) == %d\n"
      % (pkg, func, func, func, expected))
    prompt = ("用 append_file 在 dgtf_memory/evals/work/%s/calc.py 末尾追加 "
              "%s(a, b) 返回 %s。然后运行目标测试，不要搜索。"
              % (pkg, func, body))
    return name, prompt, "dgtf_memory/evals/work/test_%s.py" % pkg


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    cases = [
        seed_move("m1", "mul", "a * b", 6),
        seed_move("m2", "add", "a + b", 5),
        seed_move("m3", "square", "a * a", 4),
        seed_replace("r1", "calc.py", "a - b", "a + b", "6"),
        seed_replace("r2", "calc.py", "a / b", "a * b", "8"),
        seed_replace("r3", "calc.py", "a + 1", "a + 2", "6"),
        seed_append("a1", "mul", "a * b", 8),
        seed_append("a2", "div", "a // b", 2),
        seed_append("a3", "maxx", "max(a, b)", 4),
        seed_append("a4", "double", "a * 2", 8),
    ]
    rows = []
    for name, prompt, test in cases:
        before = bool(al._exec_tool("run_tests", {"path": test}).get("ok"))
        t0 = time.time()
        try:
            d = call(prompt, test)
            row = {"case": name, "before_ok": before, "ok": d.get("ok"),
                   "after_ok": d.get("after_ok"),
                   "rolled_back": d.get("rolled_back"),
                   "steps": len(d.get("steps") or []),
                   "elapsed_s": round(time.time() - t0, 1),
                   "answer": str(d.get("answer") or "")[:400]}
        except Exception as exc:
            row = {"case": name, "before_ok": before, "ok": False,
                   "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    passed = sum(1 for r in rows if r.get("ok"))
    out = {"schema": "dgtf.refactor_batch10.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "n": len(rows), "pass": passed, "rows": rows}
    p = ROOT / "docs" / "reports" / ("refactor_batch10_" +
                                    time.strftime("%Y%m%d_%H%M%S") + ".json")
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                 encoding="utf-8")
    md = ["# 10 例结构化重构评测", "", "- n=%d pass=%d" % (len(rows), passed), "",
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
