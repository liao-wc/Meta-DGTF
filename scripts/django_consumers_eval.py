# -*- coding: utf-8 -*-
"""Django migration with separate consumer call sites (12 files)."""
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
MODULES = ("text.py", "html.py", "dates.py", "http.py", "tree.py",
           "encoding.py")


def token():
    return (ROOT / "dgtf_memory" / ".access_token").read_text(
        encoding="utf-8").strip()


def call(prompt, test_path, steps=45):
    u = (BASE + "/api/agent/loop/engineer?q=" + urllib.parse.quote(prompt) +
         "&test=" + urllib.parse.quote(test_path) +
         "&steps=" + str(steps) + "&t=" + token())
    ctx = ssl._create_unverified_context()
    return json.loads(urllib.request.urlopen(
        u, context=ctx, timeout=480).read().decode("utf-8", "replace"))


def main():
    root = WORK / "repo_django_consumers"
    if root.exists():
        shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(REPO_SRC, root,
                    ignore=shutil.ignore_patterns(
                        "__pycache__", ".git", "docs", "tests",
                        "js_tests", "extras", "scripts", ".github", ".tx"))
    utils = root / "django" / "utils"
    (utils / "legacycore.py").write_text(
        "def legacy_norm(a, b):\n    return str(a) + '-' + str(b)\n",
        encoding="utf-8")
    for fname in MODULES:
        mod = fname[:-3]
        fp = utils / fname
        if not fp.is_file():
            print("MISSING", fname)
            return 1
        fp.write_text(
            fp.read_text(encoding="utf-8") + "\n"
            "from .legacycore import legacy_norm\n\n"
            "def legacy_" + mod + "(a, b):\n"
            "    return legacy_norm(a, b)\n", encoding="utf-8")
        (utils / ("consumer_" + mod + ".py")).write_text(
            "from ." + mod + " import legacy_" + mod + "\n\n"
            "def use_" + mod + "(a, b):\n"
            "    return legacy_" + mod + "(a, b)\n", encoding="utf-8")
    test = WORK / "test_django_consumers.py"
    imports = "\n".join(
        "from django.utils.consumer_%s import use_%s" % (m[:-3], m[:-3])
        for m in MODULES)
    imports += "\n" + "\n".join(
        "from django.utils.%s import new_%s" % (m[:-3], m[:-3])
        for m in MODULES)
    asserts = "\n".join(
        "    assert use_%s('a', 'b') == 'a/b'" % m[:-3] for m in MODULES)
    asserts += "\n" + "\n".join(
        "    assert new_%s('a', 'b') == 'a/b'" % m[:-3] for m in MODULES)
    test.write_text("""import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent / 'repo_django_consumers'))
from django.utils.newcore import norm
%s

def test_django_consumer_migration():
    assert norm('a', 'b') == 'a/b'
%s
    src = Path(__file__).parent / 'repo_django_consumers' / 'django'
    bad = [str(x) for x in src.rglob('*.py')
           if 'legacy_norm' in x.read_text(encoding='utf-8')]
    assert not bad, bad
""" % (imports, asserts), encoding="utf-8")
    rel = "dgtf_memory/evals/work/test_django_consumers.py"
    mapping = "\n".join(
        "- django/utils/%s: legacy_%s -> new_%s" % (m, m[:-3], m[:-3])
        for m in MODULES)
    consumers = "\n".join(
        "- django/utils/consumer_%s.py: use_%s 改调 new_%s" % (
            m[:-3], m[:-3], m[:-3]) for m in MODULES)
    prompt = ("在 dgtf_memory/evals/work/repo_django_consumers 完成迁移：\n"
              "1. 新建 django/utils/newcore.py，norm(a,b)=str(a)+'/'+str(b)\n"
              "2. provider 文件旧符号改名并改调 norm：\n" + mapping +
              "\n3. consumer 调用点同步更新：\n" + consumers +
              "\n4. 删除 django/utils/legacycore.py\n"
              "5. 全仓不再出现 legacy_norm 或旧 legacy_<mod> 符号\n"
              "6. 运行目标测试 "
              "dgtf_memory/evals/work/test_django_consumers.py")
    t0 = time.time()
    d = call(prompt, rel)
    ok = bool(d.get("ok"))
    row = {"case": "django_consumer_migration", "ok": ok,
           "after_ok": d.get("after_ok"), "rolled_back": d.get("rolled_back"),
           "steps": len(d.get("steps") or []),
           "elapsed_s": round(time.time() - t0, 1),
           "answer": str(d.get("answer") or "")[:350]}
    out = {"schema": "dgtf.django_consumers.v1",
           "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
           "repo": "django/django v5.0.14", "files": 12,
           "n": 1, "pass": 1 if ok else 0, "rows": [row]}
    fp = ROOT / "docs" / "reports" / (
        "django_consumers_" + time.strftime("%Y%m%d_%H%M%S") + ".json")
    fp.write_text(json.dumps(out, ensure_ascii=False, indent=1) + "\n",
                  encoding="utf-8")
    print(json.dumps({"ok": True, "pass": out["pass"], "row": row,
                      "out": str(fp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
