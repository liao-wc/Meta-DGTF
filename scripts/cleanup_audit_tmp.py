#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Archive and remove old _audit_tmp files (low-risk maintenance)."""
import argparse
import json
import time
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = ROOT / "_audit_tmp"
ARCHIVE_DIR = ROOT / "dgtf_memory" / "audit_archives"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    cutoff = time.time() - max(1, a.days) * 86400
    files = []
    if TMP.is_dir():
        for p in TMP.rglob("*"):
            try:
                if p.is_file() and p.stat().st_mtime < cutoff:
                    files.append(p)
            except Exception:
                pass
    total = sum(p.stat().st_size for p in files)
    out = {"ok": True, "apply": bool(a.apply), "days": a.days,
           "tmp": str(TMP), "files": len(files), "bytes": total,
           "cutoff_ts": cutoff}
    if not files:
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    if not a.apply:
        out["sample"] = [str(p.relative_to(TMP)) for p in files[:10]]
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 0
    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    arch = ARCHIVE_DIR / ("audit_tmp_%s.zip" % time.strftime("%Y%m%d_%H%M%S"))
    added = 0
    with zipfile.ZipFile(arch, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=6) as zf:
        for p in files:
            try:
                zf.write(p, arcname=str(p.relative_to(ROOT)))
                added += 1
            except Exception:
                pass
    ok_zip = False
    try:
        with zipfile.ZipFile(arch, "r") as zf:
            ok_zip = zf.testzip() is None
    except Exception:
        ok_zip = False
    if not ok_zip or added == 0:
        out.update({"ok": False, "error": "archive_verify_failed",
                    "archive": str(arch), "added": added})
        print(json.dumps(out, ensure_ascii=False, indent=2))
        return 1
    removed = 0
    for p in files:
        try:
            p.unlink()
            removed += 1
        except Exception:
            pass
    out.update({"ok": True, "archive": str(arch), "archive_bytes":
                arch.stat().st_size, "added": added, "removed": removed})
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
