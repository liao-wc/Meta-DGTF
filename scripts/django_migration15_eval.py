# -*- coding: utf-8 -*-
"""Django 15-file symbol migration eval."""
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

TARGETS = (
    ("text.py", "m15_text"), ("html.py", "m15_html"),
    ("encoding.py", "m15_encoding"), ("functional.py", "m15_functional"),
    ("http.py", "m15_http"), ("deconstruct.py", "m15_deconstruct"),
    ("duration.py", "m15_duration"), ("hashable.py", "m15_hashable"),
    ("dates.py", "m15_dates"), ("deprecation.py", "m15_deprecation"),
    ("termcolors.py", "m15_termcolors"), ("timezone.py", "m15_timezone"),
    ("tree.py", "m15_tree"), ("version.py", "m15_version"),
    ("xmlutils.py", "m15_xmlutils"),
)


def token():
    return (ROOT / "dgtf_memory" / ".access_token").read_text(
        encoding="utf-8").strip()


def call(prompt, test_path, steps=50):
    u = (BASE + "/api/agent/loop/engineer?q=" + urllib.parse.quote(prompt) +
         "&test=" + urllib.parse.quote(test_path) +
         "&steps=" + str(steps) + "&t=" + token())
    ctx = ssl._create_unverified_context()
    return json.loads(urllib.request.urlopen(
        u, context=ctx, timeout=480).read().decode("utf-8", "replace"))


def main():
    root = WORK / "repo_django_migrate15"
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(REPO_SRC, root,
                    ignore=shutil.ignore_patterns(
                        "__pycache__", ".git", "docs", "tests",
                        "js_tests", "extras", "scripts", ".github", ".tx"))
    utils = root / "django" / "utils"
    (utils / "legacyutil.py").write_text(
        "def legacy_join(a, b):\n    return str(a) + '-' + str(b)\n",
        encoding="utf-8")
    for fname, fn in TARGETS:
        fp = utils / fname
        if not fp.is_file():
            print("MISSING", fname)
            return 1
        fp.write_text(
            fp.read_text(encoding="utf-8") + "\n"
            "from .legacyutil import legacy_join\n\n"
            "def " + fn + "(a, b):\n    return legacy_join(a, b)\n",
            encoding="utf-8")
    test = WORK / "test_django_migrate15.py"
    imports = "\n".join("from django.utils.%s import %s" % (
        fname[:-3], fn) for fname, fn in TARGETS)
    asserts = "\n".join(
        "    assert %s('a', 'b') == 'a/b'" % fn for _, fn in TARGETS)
    test.write_text("""import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_django_migrate15'))
from django.utils.newutil import new_join
%s

def test_django_migration15():
    assert new_join('a', 'b') == 'a/b'
%s
    src = Path(__file__).parent / 'repo_django_migrate15' / 'django'
    bad = [str(x) for x in src.rglob('*.py') if 'legacy_join' in x.read_text(encoding='utf-8')]
    assert not bad, bad
""" % (imports, asserts), encoding="utf-8")
    rel = "dgtf_memory/evals/work/test_django_migrate15.py"
    prompt = ("在 dgtf_memory/evals/work/repo_django_migrate15 中完成符号迁移："
              "把旧 django/utils/legacyutil.py 的 legacy_join 迁移到新模块 "
              "django/utils/newutil.py 的 new_join(a,b)=a+'/'+b；"
              "更新 django/utils 下 15 个文件的 import 和调用；"
              "删除旧符号，保证整个 django 包不再出现 legacy_join。"
              "可用 replace_in_files。然后运行目标测试 "
              "dgtf_memory/evals/work/test_django_migrate15.py。")
    t0 = time.time()
    d = call(prompt, rel)
    ok = bool(d.get("ok"))
    row = {"case": "django_migrate_15files", "ok": ok,
           "after_ok": d.get("after_ok"), "rolled_back": d.get("rolled_back"),
           "steps": len(d.get("steps") or []),
           "elapsed_s": round(time.time() - t0, 1),
           "answer": str(d.get("answer") or "")[:400]}
    out = {"schema": "dgtf.django_migration15.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "repo": "django/django v5.0.14", "files": len(TARGETS),
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "django_migration15_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
