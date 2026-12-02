# -*- coding: utf-8 -*-
"""Repository-level multi-file refactor eval on psf/requests."""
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
        u, context=ctx, timeout=420).read().decode("utf-8", "replace"))


def prep(name):
    target = WORK / name
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    shutil.copytree(REPO_SRC, target,
                    ignore=shutil.ignore_patterns("__pycache__", ".git"))
    return target


def write_test(name, body):
    p = WORK / ("test_multifile_" + name + ".py")
    p.write_text(body, encoding="utf-8")
    return "dgtf_memory/evals/work/test_multifile_" + name + ".py"


def seed_rename(repo):
    (repo / "src" / "requests" / "urlutil.py").write_text(
        "def normalize_name(text):\n"
        "    return str(text).strip().lower()\n", encoding="utf-8")
    utils = repo / "src" / "requests" / "utils.py"
    utils.write_text(utils.read_text(encoding="utf-8") +
                     "\nfrom .urlutil import normalize_name\n\n"
                     "def url_key(value):\n"
                     "    return normalize_name(value)\n", encoding="utf-8")
    api = repo / "src" / "requests" / "api.py"
    api.write_text(api.read_text(encoding="utf-8") +
                   "\nfrom .urlutil import normalize_name\n\n"
                   "def api_key(value):\n"
                   "    return normalize_name(value)\n", encoding="utf-8")


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_super_agent.src import agent_loop as al
    cases = []

    repo = prep("repo_multifile_new")
    test = write_test("new",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_new' / 'src'))\n"
        "from requests.slug import slugify\n"
        "from requests.utils import build_url_slug\n"
        "from requests.api import slug_url\n\n"
        "def test_feature():\n"
        "    assert slugify('Hello World') == 'hello-world'\n"
        "    assert build_url_slug('https://x/', 'Hello World') == 'https://x/hello-world'\n"
        "    assert slug_url('https://x/Hello World') == 'https://x/hello-world'\n")
    cases.append(("new_module_3files",
        "在 dgtf_memory/evals/work/repo_multifile_new 中完成三文件特性："
        "1) 新建 src/requests/slug.py，提供 slugify(text)（小写、空白转连字符、去首尾连字符）；"
        "2) 在 src/requests/utils.py 增加 build_url_slug(base, text)，用 slugify 拼接；"
        "3) 在 src/requests/api.py 增加 slug_url(url)，把 URL 最后一段 slug 化。"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_new.py，不要搜索。", test))

    repo = prep("repo_multifile_rename")
    seed_rename(repo)
    test = write_test("rename",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_rename' / 'src'))\n"
        "from requests.urlutil import slug_name\n"
        "from requests.utils import url_key\n"
        "from requests.api import api_key\n\n"
        "def test_rename():\n"
        "    assert slug_name(' Hello ') == 'hello'\n"
        "    assert url_key(' A ') == 'a'\n"
        "    assert api_key(' B ') == 'b'\n")
    cases.append(("rename_3files",
        "在 dgtf_memory/evals/work/repo_multifile_rename 中把 "
        "src/requests/urlutil.py 的 normalize_name 重命名为 slug_name，"
        "并同步更新 src/requests/utils.py 与 src/requests/api.py 的 import 和调用；"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_rename.py，不要搜索。", test))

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
    out = {"schema": "dgtf.multifile_refactor.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "repo": "psf/requests v2.32.3", "n": len(rows),
           "pass": passed, "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "multi_file_refactor_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
