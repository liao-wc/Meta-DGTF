# -*- coding: utf-8 -*-
"""Django cross-repo symbol migration eval."""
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

TARGETS = (("text.py", "dj_join_text"), ("html.py", "dj_join_html"),
           ("encoding.py", "dj_join_encoding"),
           ("functional.py", "dj_join_functional"),
           ("http.py", "dj_join_http"), ("deconstruct.py", "dj_join_deconstruct"),
           ("duration.py", "dj_join_duration"),
           ("hashable.py", "dj_join_hashable"))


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


def main():
    sys.path.insert(0, str(ROOT))
    from dgtf_engine.sa import agent_loop as al
    name = "repo_django_migrate"
    root = WORK / name
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(REPO_SRC, root,
                    ignore=shutil.ignore_patterns(
                        "__pycache__", ".git", "docs", "tests",
                        "js_tests", "extras", "scripts", ".github", ".tx"))
    utils_dir = root / "django" / "utils"
    (utils_dir / "legacyutil.py").write_text(
        "def legacy_join(a, b):\n"
        "    return str(a) + '-' + str(b)\n", encoding="utf-8")
    for fname, fn in TARGETS:
        fp = utils_dir / fname
        text = fp.read_text(encoding="utf-8")
        fp.write_text(text + "\nfrom .legacyutil import legacy_join\n\n"
                      "def " + fn + "(a, b):\n"
                      "    return legacy_join(a, b)\n", encoding="utf-8")
    test = WORK / "test_django_migrate.py"
    imports = "\n".join("from django.utils.%s import %s" % (
        fname[:-3], fn) for fname, fn in TARGETS)
    asserts = "\n".join(
        "    assert %s('a', 'b') == 'a/b'" % fn for _, fn in TARGETS)
    test.write_text("""import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_django_migrate'))
from django.utils.newutil import new_join
%s

def test_django_migration():
    assert new_join('a', 'b') == 'a/b'
%s
    src = Path(__file__).parent / 'repo_django_migrate' / 'django'
    bad = [str(x) for x in src.rglob('*.py') if 'legacy_join' in x.read_text(encoding='utf-8')]
    assert not bad, bad
""" % (imports, asserts), encoding="utf-8")
    rel = "dgtf_memory/evals/work/test_django_migrate.py"
    before = bool(al._exec_tool("run_tests", {"path": rel}).get("ok"))
    prompt = ("在 dgtf_memory/evals/work/repo_django_migrate 中完成符号迁移："
              "把旧 django/utils/legacyutil.py 的 legacy_join 迁移到新模块 "
              "django/utils/newutil.py 的 new_join(a,b)=a+'/'+b；"
              "更新 text.py/html.py/encoding.py/functional.py/http.py/"
              "deconstruct.py/duration.py/hashable.py 共 8 个文件的 import 和调用；"
              "删除 legacyutil.py 中的 legacy_join，并保证整个 django 包不再出现 legacy_join。"
              "可用 replace_in_files。然后运行目标测试 "
              "dgtf_memory/evals/work/test_django_migrate.py。")
    t0 = time.time()
    d = call(prompt, rel)
    attempts = 1
    while not d.get("ok") and attempts < 2:
        attempts += 1
        d = call(prompt, rel)
    ok = bool(d.get("ok"))
    row = {"case": "django_migrate_9files", "before_ok": before,
           "attempts": attempts, "ok": ok,
           "after_ok": d.get("after_ok"),
           "rolled_back": d.get("rolled_back"),
           "steps": len(d.get("steps") or []),
           "elapsed_s": round(time.time() - t0, 1),
           "answer": str(d.get("answer") or "")[:500]}
    out = {"schema": "dgtf.django_migration.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "repo": "django/django v5.0.14", "n": 1,
           "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "django_migration_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
