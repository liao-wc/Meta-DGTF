# -*- coding: utf-8 -*-
"""前端 JS 语法门禁：用 node --check 检查 static JavaScript。

三种用法：
  python scripts/js_syntax_check.py                 # 全部 dgtf_app/static/*.js|*.mjs
  python scripts/js_syntax_check.py --staged        # 只查已暂存（pre-commit 用）
  python scripts/js_syntax_check.py --files a.js b.js

退出码：0=通过（或 node 不可用而跳过）；1=有语法错误/文件缺失。
node 查找顺序：DSH_NODE -> PATH -> DSH 内置 runtime -> repo node_modules/.bin。
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "dgtf_app" / "static"
EXTS = (".js", ".mjs")

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:  # noqa: BLE001
    pass


def find_node() -> str:
    p = str(os.environ.get("DSH_NODE") or "").strip()
    if p and Path(p).is_file():
        return p
    w = shutil.which("node")
    if w:
        return w
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Programs" / "DeepSeek Harness" / "resources"
    direct = (base / "runtime" / "primary-runtime" / "dependencies" / "node" / "bin" / "node.exe")
    if direct.is_file():
        return str(direct)
    if base.is_dir():
        for x in base.glob("**/node.exe"):
            if x.is_file():
                return str(x)
    bindir = ROOT / "node_modules" / ".bin"
    if bindir.is_dir():
        for x in bindir.glob("node*"):
            if x.is_file():
                return str(x)
    return ""


def default_files() -> list[Path]:
    out: list[Path] = []
    if STATIC.is_dir():
        for ext in EXTS:
            out.extend(sorted(STATIC.glob("*" + ext)))
    return [p for p in out if p.is_file()]


def staged_files() -> list[Path]:
    try:
        r = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"],
                           cwd=str(ROOT), capture_output=True, timeout=60)
    except Exception:  # noqa: BLE001
        return []
    raw = (r.stdout or b"").decode("utf-8", "replace")
    out: list[Path] = []
    for rel in [x for x in raw.split("\0") if x]:
        if rel.lower().endswith(EXTS):
            p = ROOT / rel
            if p.is_file():
                out.append(p)
    return out


def label(p: Path) -> str:
    try:
        return p.resolve().relative_to(ROOT).as_posix()
    except Exception:  # noqa: BLE001
        return str(p)


def check(files: list[Path], node: str) -> list[dict]:
    results: list[dict] = []
    for p in files:
        if not p.is_file():
            results.append({"file": label(p), "ok": False, "error": "file missing"})
            continue
        try:
            r = subprocess.run([node, "--check", str(p)], capture_output=True,
                               text=True, encoding="utf-8", errors="replace",
                               timeout=60)
            err = ((r.stderr or "") + (r.stdout or "")).strip()
            results.append({"file": label(p), "ok": r.returncode == 0,
                            "error": "" if r.returncode == 0 else err[-800:]})
        except Exception as exc:  # noqa: BLE001
            results.append({"file": label(p), "ok": False,
                            "error": "%s: %s" % (type(exc).__name__, exc)})
    return results


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--staged", action="store_true")
    ap.add_argument("--files", nargs="*", default=None)
    ap.add_argument("--json-out", default="")
    ap.add_argument("--quiet", action="store_true")
    a = ap.parse_args(argv)
    if a.files:
        files = [Path(x) for x in a.files]
    elif a.staged:
        files = staged_files()
    else:
        files = default_files()
    node = find_node()
    if not files:
        doc = {"ok": True, "node": node, "checked": 0, "bad": 0,
               "results": [], "note": "no js files"}
    elif not node:
        # 找不到 node 时 fail-open，但明确打印 skip；pre-commit 会提示安装/设置 DSH_NODE。
        doc = {"ok": True, "skipped": True, "node": "",
               "reason": "node not found (DSH_NODE/PATH/DSH runtime/node_modules)",
               "checked": 0, "bad": 0, "results": []}
    else:
        results = check(files, node)
        bad = [x for x in results if not x["ok"]]
        doc = {"ok": not bad, "node": node, "checked": len(results),
               "bad": len(bad), "results": results}
    if a.quiet:
        print("js_syntax: %s files, %s bad%s"
              % (doc.get("checked", 0), doc.get("bad", 0),
                 "" if doc.get("ok") else " -> " + json.dumps(
                     [x for x in doc.get("results", []) if not x.get("ok")],
                     ensure_ascii=False)))
    else:
        print(json.dumps(doc, ensure_ascii=False, indent=1))
    if a.json_out:
        op = Path(a.json_out)
        op.parent.mkdir(parents=True, exist_ok=True)
        op.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
        print("JSON_OUT", op)
    return 0 if doc["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
