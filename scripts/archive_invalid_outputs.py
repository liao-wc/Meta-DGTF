# -*- coding: utf-8 -*-
"""隔离失效 packed 产物：goal_verdict/goal_now 缺失的历史或并发跑次。

只移动、不删除；写入 archive/invalid_outputs_YYYYMMDD/README.md。
用法：python scripts/archive_invalid_outputs.py [--dry-run]
"""
from __future__ import annotations
import argparse, json, re, shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
ARCHIVE = ROOT / "archive"


def _ver_tuple(v):
    m = re.search(r"(\d+)\.(\d+)\.(\d+)", str(v or ""))
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)


def _invalid(path: Path) -> list:
    try:
        d = json.loads(path.read_text(encoding="utf-8", errors="replace"))
    except Exception:
        return []
    ver = _ver_tuple((d.get("provenance") or {}).get("engine_version"))
    if ver < (2, 2, 12):
        return []
    bad = []
    for layer, view in (d.get("views") or {}).items():
        if not isinstance(view, dict) or not view.get("rounds_run"):
            continue
        if not str(view.get("goal_verdict") or "").strip():
            bad.append("layer %s: goal_verdict empty" % layer)
        if not view.get("goal_now"):
            bad.append("layer %s: goal_now missing" % layer)
    return bad


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    import time
    dest = ARCHIVE / ("invalid_outputs_" + time.strftime("%Y%m%d"))
    moved = []
    seen = set()
    for pattern in ("*.packed.json", "_e2e_local/*.packed.json"):
        for p in sorted(OUT.glob(pattern)):
            if p.name in seen:
                continue
            seen.add(p.name)
            bad = _invalid(p)
            if not bad:
                continue
            print("INVALID", p.name, "|", "; ".join(bad[:3]))
            if a.dry_run:
                continue
            dest.mkdir(parents=True, exist_ok=True)
            target = dest / p.name
            shutil.move(str(p), str(target))
            moved.append(p.name)
    if moved:
        (dest / "README.md").write_text(
            "# 失效 packed 产物隔离\n\n"
            "以下产物在 G2/E2 校验中缺少 goal_verdict 或 goal_now，"
            "从 outputs/ 移入本目录留档审计，不删除：\n\n"
            + "\n".join("- " + n for n in moved) + "\n",
            encoding="utf-8")
        print("MOVED", len(moved), "->", dest)
    else:
        print("MOVED 0")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
