# -*- coding: utf-8 -*-
"""Second-real-repo (Django) multi-file refactor eval."""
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
REPO_SRC = ROOT / "dgtf_memory" / "evals" / "repos" / "django-5.0.14"
BASE = "https://127.0.0.1:8765"


def token():
    return (ROOT / "dgtf_memory" / ".access_token").read_text(
        encoding="utf-8").strip()


def call(prompt, test_path, steps=40):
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
                    ignore=shutil.ignore_patterns(
                        "__pycache__", ".git", "docs", "tests",
                        "js_tests", "extras", "scripts", ".github", ".tx"))
    return target


def run_case(al, case, repo_name, test_name, test_body, prompt):
    prep(repo_name)
    test = WORK / test_name
    test.write_text(test_body, encoding="utf-8")
    rel = "dgtf_memory/evals/work/" + test_name
    before = bool(al._exec_tool("run_tests", {"path": rel}).get("ok"))
    t0 = time.time()
    d = call(prompt, rel)
    attempts = 1
    while not d.get("ok") and attempts < 2:
        attempts += 1
        d = call(prompt, rel)
    return {"case": case, "before_ok": before, "attempts": attempts,
            "ok": d.get("ok"), "after_ok": d.get("after_ok"),
            "rolled_back": d.get("rolled_back"),
            "steps": len(d.get("steps") or []),
            "elapsed_s": round(time.time() - t0, 1),
            "answer": str(d.get("answer") or "")[:500]}


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    rows = []

    rows.append(run_case(
        al, "django_5files", "repo_django_multifile",
        "test_django_multifile.py",
        """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_django_multifile'))
from django.utils.textnorm import normalize_space
from django.utils.text import norm_text
from django.utils.html import norm_html
from django.utils.encoding import norm_encoding
from django.utils.functional import norm_functional

def test_django_multifile():
    assert normalize_space(' A  B ') == 'a b'
    assert norm_text(' A  B ') == 'a b'
    assert norm_html(' A  B ') == 'a b'
    assert norm_encoding(' A  B ') == 'a b'
    assert norm_functional(' A  B ') == 'a b'
""",
        "在 dgtf_memory/evals/work/repo_django_multifile 中完成五文件特性："
        "1) 新建 django/utils/textnorm.py，提供 normalize_space(text)"
        "（转小写、连续空白压成一个空格、去首尾空格）；"
        "2) 在 django/utils/text.py 增加 norm_text(text)；"
        "3) django/utils/html.py 增加 norm_html(text)；"
        "4) django/utils/encoding.py 增加 norm_encoding(text)；"
        "5) django/utils/functional.py 增加 norm_functional(text)；"
        "后 4 个函数都直接调用 normalize_space。"
        "然后运行目标测试 dgtf_memory/evals/work/test_django_multifile.py，"
        "不要搜索。"))

    rows.append(run_case(
        al, "django_10files", "repo_django_ten", "test_django_ten.py",
        """import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_django_ten'))
from django.utils.textnorm10 import normalize_space
from django.utils.text import norm_text10
from django.utils.html import norm_html10
from django.utils.encoding import norm_encoding10
from django.utils.functional import norm_functional10
from django.utils.http import norm_http10
from django.utils.deconstruct import norm_deconstruct10
from django.utils.duration import norm_duration10
from django.utils.hashable import norm_hashable10
from django.utils.inspect import norm_inspect10

def test_django_ten():
    vals = [normalize_space(' A  B '), norm_text10(' A  B '),
            norm_html10(' A  B '), norm_encoding10(' A  B '),
            norm_functional10(' A  B '), norm_http10(' A  B '),
            norm_deconstruct10(' A  B '), norm_duration10(' A  B '),
            norm_hashable10(' A  B '), norm_inspect10(' A  B ')]
    assert all(v == 'a b' for v in vals)
""",
        "在 dgtf_memory/evals/work/repo_django_ten 中完成十文件特性："
        "1) 新建 django/utils/textnorm10.py，提供 normalize_space(text)"
        "（转小写、连续空白压成一个空格、去首尾空格）；"
        "2) 在 django/utils/text.py 增加 norm_text10(text)；"
        "3) django/utils/html.py 增加 norm_html10(text)；"
        "4) django/utils/encoding.py 增加 norm_encoding10(text)；"
        "5) django/utils/functional.py 增加 norm_functional10(text)；"
        "6) django/utils/http.py 增加 norm_http10(text)；"
        "7) django/utils/deconstruct.py 增加 norm_deconstruct10(text)；"
        "8) django/utils/duration.py 增加 norm_duration10(text)；"
        "9) django/utils/hashable.py 增加 norm_hashable10(text)；"
        "10) django/utils/inspect.py 增加 norm_inspect10(text)；"
        "后 9 个函数都直接调用 normalize_space。"
        "然后运行目标测试 dgtf_memory/evals/work/test_django_ten.py，不要搜索。"))

    passed = sum(1 for r in rows if r.get("ok"))
    out = {"schema": "dgtf.second_repo_refactor.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "repo": "django/django v5.0.14", "n": len(rows),
           "pass": passed, "rows": rows}
    fp = ROOT / "docs" / "reports" / (
        "second_repo_refactor_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "n": len(rows), "pass": passed,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
