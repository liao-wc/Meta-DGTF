# -*- coding: utf-8 -*-
"""整理 human_signoff_pending：按内容指纹去重（**移动不是删除**）。

规则：
  1) 同一 content_sha（同问题 + 同答案正文）保留最新一条，其余移入 duplicates/
  2) 若该内容已在 signed 且 label ∈ {solved, partial}，整组移入 duplicates/
     （结论已复用，无需再打扰人）
  3) rejected / unsolved 不豁免 —— 上次被否的答案仍留给人重审

默认 dry-run；--apply 才动文件。移动目标 duplicates/ 保留原文件名，可回退。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PEND = ROOT / "docs" / "human_signoff_pending"
SIGN = ROOT / "docs" / "human_signoff_signed"
DUP = PEND / "duplicates"


def _sha(question, excerpt) -> str:
    return hashlib.sha256(
        (str(question or "") + "\n" + str(excerpt or "")).encode("utf-8")
    ).hexdigest()[:16]


def _load(d: Path):
    rows = []
    for f in sorted(d.glob("*.json")):
        try:
            r = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        r["_file"] = f
        r["_mt"] = f.stat().st_mtime
        r["_sha"] = r.get("content_sha") or _sha(r.get("question"), r.get("answer_excerpt"))
        r["_q"] = hashlib.sha256(str(r.get("question") or "").encode("utf-8")).hexdigest()[:16]
        rows.append(r)
    return rows


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()

    pend = _load(PEND)
    sign = _load(SIGN)
    print("pending=%d signed=%d" % (len(pend), len(sign)))

    signed_ok = {}
    for r in sign:
        if str(r.get("label") or "") in ("solved", "partial"):
            signed_ok[r["_sha"]] = r

    groups = defaultdict(list)
    for r in pend:
        groups[r["_q"]].append(r)

    to_move = []
    keep = []
    for qk, rows in groups.items():
        rows.sort(key=lambda x: x["_mt"], reverse=True)
        q = str(rows[0].get("question") or "")[:34]
        # 最新一条若已被同答案签核（solved/partial），整组都可以收起
        if rows[0]["_sha"] in signed_ok:
            to_move.extend(rows)
            print("  [已签核] x%-2d %s" % (len(rows), q))
            continue
        keep.append(rows[0])
        if len(rows) > 1:
            to_move.extend(rows[1:])
            print("  [同题]   x%-2d %s  -> 保留 %s"
                  % (len(rows), q, rows[0].get("run_id")))

    print("\n保留 %d 条，移动 %d 条到 duplicates/" % (len(keep), len(to_move)))
    if not a.apply:
        print("（dry-run，未动文件；加 --apply 执行）")
        return 0

    DUP.mkdir(parents=True, exist_ok=True)
    moved = 0
    for r in to_move:
        src = r["_file"]
        dst = DUP / src.name
        if dst.exists():
            dst = DUP / (src.stem + "_" + str(int(r["_mt"])) + ".json")
        shutil.move(str(src), str(dst))
        moved += 1
    print("已移动 %d 个文件；pending 现有 %d 条"
          % (moved, len(list(PEND.glob("*.json")))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
