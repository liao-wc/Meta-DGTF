# -*- coding: utf-8 -*-
"""源码头部卫生：生产引擎 docstring 不得写补丁/变更日志。

规则：
- 源码头部只保留版本、用途、文档入口；
- 版本补丁日志必须写在 CHANGELOG.md / docs/releases/；
- 发现 ★ V2.x 补丁 / 补丁（ / 变更日志 正文即判红。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "docs" / "engine_header_latest.json"
BAD = [
    re.compile(r"^\s*★\s*V\d+\.\d+.*补丁"),
    re.compile(r"^\s*★\s*V\d+\.\d+.*变更"),
    re.compile(r"^\s*V\d+\.\d+\.\d+\s*补丁（"),
]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", default="")
    ap.add_argument("--json-out", default=str(DEFAULT_OUT))
    a = ap.parse_args(argv)
    eng = Path(a.engine) if a.engine else None
    if eng is None:
        try:
            sys.path.insert(0, str(ROOT / "dgtf_app"))
            import engine_runner  # noqa: PLC0415
            eng = Path(engine_runner.find_engine())
        except Exception as exc:  # noqa: BLE001
            print("FAIL cannot resolve engine: %s" % exc)
            return 1
    try:
        text = eng.read_text(encoding="utf-8", errors="replace")
    except OSError as exc:
        print("FAIL cannot read %s: %s" % (eng, exc))
        return 1
    m = re.search(r'"""(.*?)"""', text, re.S)
    head = m.group(1) if m else text[:4000]
    bad = []
    for ln in head.splitlines():
        if any(p.search(ln) for p in BAD):
            bad.append(ln.strip()[:240])
    ok = not bad
    out = {"ok": ok, "engine": str(eng), "engine_name": eng.name,
           "bad": bad, "rule": "源码头部不写补丁/变更日志；只保留版本/用途/文档入口",
           "docs": ["CHANGELOG.md", "docs/releases/ENGINE_PATCH_HISTORY.md"]}
    p = Path(a.json_out)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=1))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
