# -*- coding: utf-8 -*-
"""B. 归档重复题目的旧产物：可逆移动，不删除。"""
from __future__ import annotations
import argparse, hashlib, json, re, shutil
from collections import defaultdict
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
ARCHIVE = OUT / "_archive_duplicates"
REPORT = ROOT / "docs" / "output_duplicates_archive_latest.json"
SIDECARS = (".packed.json", ".md", ".legacy.md", ".audit.json", ".trace.json")


def _norm(q):
    return re.sub(r"\s+", "", str(q or "")).lower()


def _sha(p: Path):
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def build(apply: bool = False) -> dict:
    packs = sorted(OUT.glob("*.packed.json"))
    groups = defaultdict(list)
    qtext = {}
    for p in packs:
        try:
            d = json.loads(p.read_text(encoding="utf-8", errors="replace"))
        except Exception:  # noqa: BLE001
            continue
        n = _norm(d.get("question"))
        if n:
            groups[n].append(p)
            qtext[n] = str(d.get("question") or "")
    groups = {n: v for n, v in groups.items() if len(v) > 1}
    moved = []
    for n, ps in groups.items():
        ordered = sorted(ps, key=lambda p: p.stat().st_mtime, reverse=True)
        canonical = ordered[0]
        for p in ordered[1:]:
            stem = p.name[:-len(".packed.json")]
            for suf in SIDECARS:
                src = OUT / (stem + suf)
                if not src.is_file():
                    continue
                dst = ARCHIVE / src.name
                if dst.exists():
                    continue
                rec = {"question": qtext.get(n, ""), "canonical": canonical.name,
                       "source": str(src.relative_to(ROOT)), "archive": str(dst.relative_to(ROOT)),
                       "sha256": _sha(src), "bytes": src.stat().st_size}
                if apply:
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    shutil.move(str(src), str(dst))
                moved.append(rec)
    out = {"schema": "dgtf.output_duplicates_archive.v1",
           "generated_at": datetime.now().isoformat(timespec="seconds"),
           "apply": bool(apply), "groups": len(groups),
           "files": len(moved), "bytes": sum(x["bytes"] for x in moved),
           "archive_dir": str(ARCHIVE.relative_to(ROOT)),
           "note": "旧重复产物移动归档，不删除；可用 manifest 逐文件恢复。",
           "moved": moved}
    REPORT.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    o = build(a.apply)
    print(json.dumps({"ok": True, "apply": o["apply"], "groups": o["groups"],
                      "files": o["files"], "bytes": o["bytes"],
                      "report": str(REPORT)}, ensure_ascii=False))
