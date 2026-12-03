# -*- coding: utf-8 -*-
"""Real-repository (requests) refactor eval with target tests."""
import json
import shutil
import ssl
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "dgtf_memory" / "evals" / "work"
REPO_SRC = ROOT / "dgtf_memory" / "evals" / "repos" / "requests-2.32.3"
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


def prep(repo_name):
    target = WORK / repo_name
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(REPO_SRC, target,
                    ignore=shutil.ignore_patterns("__pycache__", ".git"))
    return target


def test_file(name, body):
    p = WORK / ("test_realrepo_" + name + ".py")
    p.write_text(body, encoding="utf-8")
    return "dgtf_memory/evals/work/test_realrepo_" + name + ".py"


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    cases = []

    repo = prep("repo_append_compat")
    test = test_file("append_compat",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_append_compat' / 'src'))\n"
        "from requests.compat import slugify\n\n\ndef test_slugify():\n"
        "    assert slugify('Hello World') == 'hello-world'\n")
    cases.append(("append_compat",
        "用 append_file 在 dgtf_memory/evals/work/repo_append_compat/src/requests/"
        "compat.py 末尾追加 slugify(text)（小写、空白转连字符、去首尾连字符）。"
        "然后运行目标测试，不要搜索。", test))

    repo = prep("repo_append_utils")
    test = test_file("append_utils",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_append_utils' / 'src'))\n"
        "from requests.utils import truncate\n\n\ndef test_truncate():\n"
        "    assert truncate('abcdef', 4) == 'abcd'\n")
    cases.append(("append_utils",
        "用 append_file 在 dgtf_memory/evals/work/repo_append_utils/src/requests/"
        "utils.py 末尾追加 truncate(s, n) 返回 s[:n]。然后运行目标测试，不要搜索。",
        test))

    repo = prep("repo_replace")
    (repo / "src" / "requests" / "compat.py").open("a", encoding="utf-8").write(
        "\n\ndef add(a, b):\n    return a - b\n")
    test = test_file("replace",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_replace' / 'src'))\n"
        "from requests.compat import add\n\n\ndef test_add():\n"
        "    assert add(2, 3) == 5\n")
    cases.append(("replace_bug",
        "用 replace_in_file 修改 dgtf_memory/evals/work/repo_replace/src/requests/"
        "compat.py：old=return a - b，new=return a + b。然后运行目标测试，不要搜索。",
        test))

    repo = prep("repo_multi")
    test = test_file("multi",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_multi' / 'src'))\n"
        "from requests.compat import slugify\nfrom requests.utils import truncate\n\n"
        "def test_both():\n"
        "    assert slugify('A B') == 'a-b'\n"
        "    assert truncate('abcdef', 3) == 'abc'\n")
    cases.append(("multi_file",
        "用 append_file 在 dgtf_memory/evals/work/repo_multi/src/requests/compat.py "
        "末尾追加 slugify(text)，并在 .../utils.py 末尾追加 truncate(s, n)。"
        "然后运行目标测试，不要搜索。", test))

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
                   "answer": str(d.get("answer") or "")[:500]}
        except Exception as exc:
            row = {"case": name, "before_ok": before, "ok": False,
                   "error": "%s: %s" % (type(exc).__name__, str(exc)[:200])}
        rows.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    passed = sum(1 for r in rows if r.get("ok"))
    out = {"schema": "dgtf.real_repo_refactor_batch.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "repo": "psf/requests v2.32.3", "n": len(rows),
           "pass": passed, "rows": rows}
    p = ROOT / "docs" / "reports" / ("real_repo_refactor_" +
                                    time.strftime("%Y%m%d_%H%M%S") + ".json")
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                 encoding="utf-8")
    md = ["# 真实仓库重构批量（requests）", "",
          "- n=%d pass=%d" % (len(rows), passed), "",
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
