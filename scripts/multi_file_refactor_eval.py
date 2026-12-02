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


def call(prompt, test_path, steps=24):
    u = (BASE + "/api/agent/loop/engineer?q=" + urllib.parse.quote(prompt) +
         "&test=" + urllib.parse.quote(test_path) +
         "&steps=" + str(steps) + "&t=" + token())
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

    repo = prep("repo_multifile_four")
    test = write_test("four",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_four' / 'src'))\n"
        "from requests.tokenize import split_tokens\n"
        "from requests.utils import normalize_tokens\n"
        "from requests.api import token_count\n"
        "from requests.compat import is_tokenized\n\n"
        "def test_four():\n"
        "    assert split_tokens('A,b c') == ['a', 'b', 'c']\n"
        "    assert normalize_tokens('A,b c') == 'a,b,c'\n"
        "    assert token_count('A,b c') == 3\n"
        "    assert is_tokenized('a,b') is True\n")
    cases.append(("feature_4files",
        "在 dgtf_memory/evals/work/repo_multifile_four 中完成四文件特性："
        "1) 新建 src/requests/tokenize.py，提供 split_tokens(text)（逗号/空白分割、转小写、去空项）；"
        "2) src/requests/utils.py 增加 normalize_tokens(text)，用 split_tokens 以逗号拼接；"
        "3) src/requests/api.py 增加 token_count(text)，返回 token 数；"
        "4) src/requests/compat.py 增加 is_tokenized(text)，含逗号返回 True。"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_four.py，不要搜索。", test))

    repo = prep("repo_multifile_bugfix")
    (repo / "src" / "requests" / "urlutil.py").write_text(
        "def join_parts(a, b):\n"
        "    return str(a).strip() + str(b).strip()\n", encoding="utf-8")
    utils = repo / "src" / "requests" / "utils.py"
    utils.write_text(utils.read_text(encoding="utf-8") +
                     "\nfrom .urlutil import join_parts\n\n"
                     "def path_join(a, b):\n"
                     "    return join_parts(a, b)\n", encoding="utf-8")
    api = repo / "src" / "requests" / "api.py"
    api.write_text(api.read_text(encoding="utf-8") +
                   "\nfrom .urlutil import join_parts\n\n"
                   "def url_join(a, b):\n"
                   "    return join_parts(a, b)\n", encoding="utf-8")
    test = write_test("bugfix",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_bugfix' / 'src'))\n"
        "from requests.urlutil import join_parts\n"
        "from requests.utils import path_join\n"
        "from requests.api import url_join\n\n"
        "def test_join():\n"
        "    assert join_parts('a', 'b') == 'a/b'\n"
        "    assert path_join('a', 'b') == 'a/b'\n"
        "    assert url_join('a', 'b') == 'a/b'\n")
    cases.append(("bugfix_3files",
        "在 dgtf_memory/evals/work/repo_multifile_bugfix 中修复 join_parts："
        "两个部分之间必须有 '/' 分隔符；并检查 src/requests/utils.py 与 "
        "src/requests/api.py 的调用仍正确。然后运行目标测试 "
        "dgtf_memory/evals/work/test_multifile_bugfix.py，不要搜索。", test))

    repo = prep("repo_multifile_class")
    (repo / "src" / "requests" / "urlutil.py").write_text(
        "class legacyName:\n"
        "    def __init__(self, value):\n"
        "        self.value = str(value).strip().lower()\n",
        encoding="utf-8")
    utils = repo / "src" / "requests" / "utils.py"
    utils.write_text(utils.read_text(encoding="utf-8") +
                     "\nfrom .urlutil import legacyName\n\n"
                     "def make_name(value):\n"
                     "    return legacyName(value).value\n", encoding="utf-8")
    api = repo / "src" / "requests" / "api.py"
    api.write_text(api.read_text(encoding="utf-8") +
                   "\nfrom .urlutil import legacyName\n\n"
                   "def api_name(value):\n"
                   "    return legacyName(value).value\n", encoding="utf-8")
    test = write_test("class",
        "import sys\nfrom pathlib import Path\n"
        "sys.path.insert(0, str(Path(__file__).parent / 'repo_multifile_class' / 'src'))\n"
        "from requests.urlutil import UrlName\n"
        "from requests.utils import make_name\n"
        "from requests.api import api_name\n\n"
        "def test_rename_class():\n"
        "    assert UrlName(' A ').value == 'a'\n"
        "    assert make_name(' A ') == 'a'\n"
        "    assert api_name(' B ') == 'b'\n")
    cases.append(("rename_class_3files",
        "在 dgtf_memory/evals/work/repo_multifile_class 中把 "
        "src/requests/urlutil.py 的类 legacyName 重命名为 UrlName，"
        "并同步更新 src/requests/utils.py 与 src/requests/api.py 的 import 和调用；"
        "然后运行目标测试 dgtf_memory/evals/work/test_multifile_class.py，不要搜索。", test))

    rows = []
    for name, prompt, test in cases:
        before = bool(al._exec_tool("run_tests", {"path": test}).get("ok"))
        t0 = time.time()
        try:
            d = call(prompt, test)
            attempts = 1
            while not d.get("ok") and attempts < 2:
                attempts += 1
                d = call(prompt, test)
            row = {"case": name, "before_ok": before, "ok": d.get("ok"),
                   "attempts": attempts,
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
