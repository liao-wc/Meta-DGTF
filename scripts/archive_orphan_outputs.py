# -*- coding: utf-8 -*-
"""Archive orphan artifacts (reversible) to clear md/packed pairing gaps.

- md without .packed.json  -> outputs/archive/md_only/
- packed without .md       -> outputs/archive/packed_only/
- manifest JSON records every move; --restore puts them back.
"""
from __future__ import annotations
import argparse
import json
import shutil
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
ARCH = OUT / "archive"


def _pairs():
    mds = {p.name[:-3]: p for p in OUT.glob("*.md")}
    packs = {p.name[:-len(".packed.json")]: p
             for p in OUT.glob("*.packed.json")}
    return mds, packs


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--restore", default="", help="manifest path")
    a = ap.parse_args()
    if a.restore:
        mp = Path(a.restore)
        man = json.loads(mp.read_text(encoding="utf-8"))
        n = 0
        for row in man.get("moved") or []:
            src = ARCH / row["kind"] / row["name"]
            dst = OUT / row["name"]
            if src.is_file() and not dst.exists():
                shutil.move(str(src), str(dst))
                n += 1
        print(json.dumps({"ok": True, "restored": n, "manifest": str(mp)},
                         ensure_ascii=False))
        return 0
    mds, packs = _pairs()
    md_only = sorted(set(mds) - set(packs))
    packed_only = sorted(set(packs) - set(mds))
    plan = [("md_only", mds[k]) for k in md_only] + \
           [("packed_only", packs[k]) for k in packed_only]
    print(json.dumps({"ok": True, "md_only": len(md_only),
                      "packed_only": len(packed_only),
                      "apply": bool(a.apply)}, ensure_ascii=False))
    if not a.apply:
        return 0
    for sub in ("md_only", "packed_only"):
        (ARCH / sub).mkdir(parents=True, exist_ok=True)
    moved = []
    for kind, src in plan:
        dst = ARCH / kind / src.name
        if dst.exists():
            continue
        shutil.move(str(src), str(dst))
        moved.append({"kind": kind, "name": src.name})
    mp = ARCH / ("manifest_%s.json" % time.strftime("%Y%m%d_%H%M%S"))
    mp.write_text(json.dumps({"ts": time.time(), "moved": moved},
                             ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": True, "moved": len(moved),
                      "manifest": str(mp)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
