# -*- coding: utf-8 -*-
"""从 packed 回放生成缺失的 md（只补缺口，不覆盖、不删除）。

用法：
  python scripts/export_packed_md.py --dry-run --limit 5   # 预览
  python scripts/export_packed_md.py --apply               # 实际补齐

规则：
- 只在 outputs/ 下、仅当同名 md 不存在时写入；
- md 头部标注「由 packed 回放生成」+ 源 packed 文件名 + 回放时间；
- 答案正文为空（<50 字符）的 packed 跳过，不生成空壳 md。
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"


def _base(stem: str) -> str:
    m = re.match(r"^(\d{8}_\d{6}|[A-Za-z_]+?)_(.+)$", stem)
    return m.group(2) if m else stem


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true", help="实际写盘（默认 dry-run）")
    ap.add_argument("--limit", type=int, default=0, help="最多处理条数，0=全部")
    a = ap.parse_args()
    mds = {_base(p.stem) for p in OUT.glob("*.md")}
    todo = []
    for f in sorted(OUT.glob("*.packed.json")):
        base = _base(f.stem.replace(".packed", ""))
        if base in mds:
            continue
        try:
            d = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        ans = str(((d.get("quality") or {}).get("answer_summary") or {}).get("answer") or "")
        if len(ans.strip()) < 50:
            continue
        todo.append((f, d, ans))
    if a.limit and a.limit > 0:
        todo = todo[:a.limit]
    stamp = time.strftime("%Y-%m-%dT%H:%M:%S")
    done = 0
    for f, d, ans in todo:
        target = OUT / (f.stem.replace(".packed", "") + ".md")
        if target.exists():
            continue
        prov = d.get("provenance") or {}
        q = str(d.get("question") or "")
        qa = d.get("quality") or {}
        body = [
            "# %s" % (q or target.stem),
            "",
            "> 由 packed 回放生成（%s）；源文件「%s」；引擎「%s」。"
            % (stamp, f.name, prov.get("engine_version") or "unknown"),
            "",
            "## 答案",
            "",
            ans.strip(),
            "",
            "## 质量摘要",
            "",
            "- answer_ready: %s" % qa.get("answer_ready"),
            "- answer_quality: %s" % qa.get("answer_quality"),
            "- coverage: %s" % qa.get("coverage"),
            "- flags: %s" % (", ".join(map(str, (qa.get("flags") or []))) or "-"),
            "",
        ]
        if a.apply:
            target.write_text("\n".join(body), encoding="utf-8")
            done += 1
        print(("WRITE " if a.apply else "DRY   ") + target.name)
    print(json.dumps({"ok": True, "candidates": len(todo), "written": done,
                      "apply": bool(a.apply)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
