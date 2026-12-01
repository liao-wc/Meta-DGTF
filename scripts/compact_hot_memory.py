# -*- coding: utf-8 -*-
"""Compact EML hot memory: keep latest semantic per key + recent episodic.

Archived rows are appended to memory.archive.jsonl (never deleted).
Usage: python scripts/compact_hot_memory.py [--apply] [--keep-last 5000]
"""
from __future__ import annotations
import argparse
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEM = ROOT / "dgtf_memory" / "native" / "memory.jsonl"
ARCH = ROOT / "dgtf_memory" / "native" / "memory.archive.jsonl"
MAN = ROOT / "dgtf_memory" / "native" / "compact_manifest_latest.json"


def _rows(path):
    out = []
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            d = json.loads(line)
        except Exception:
            continue
        if isinstance(d, dict) and d.get("id"):
            out.append(d)
    return out


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    ap.add_argument("--keep-last", type=int, default=5000)
    a = ap.parse_args()
    rows = _rows(MEM)
    if not rows:
        print(json.dumps({"ok": True, "rows": 0}, ensure_ascii=False))
        return 0
    semantic = [d for d in rows if str(d.get("plane") or "") == "semantic"]
    episodic = [d for d in rows if str(d.get("plane") or "") != "semantic"]
    latest = {}
    for d in sorted(semantic, key=lambda x: (float(x.get("valid_from") or 0),
                                             str(x.get("id")))):
        latest[str(d.get("key") or "")] = d
    keep_sem = list(latest.values())
    keep_epi = episodic[-max(1, int(a.keep_last)):]
    keep_ids = {str(d.get("id")) for d in keep_sem + keep_epi}
    archived = [d for d in rows if str(d.get("id")) not in keep_ids]
    new = keep_sem + keep_epi
    print(json.dumps({
        "ok": True, "apply": bool(a.apply), "before": len(rows),
        "keep": len(new), "semantic_kept": len(keep_sem),
        "episodic_kept": len(keep_epi), "archived": len(archived),
        "old_bytes": MEM.stat().st_size if MEM.is_file() else 0,
        "keep_bytes_est": sum(len(json.dumps(d, ensure_ascii=False)) + 1
                              for d in new),
    }, ensure_ascii=False))
    if not a.apply:
        return 0
    bak = MEM.with_name(MEM.name + ".%s.bak" % time.strftime("%Y%m%d_%H%M%S"))
    bak.write_bytes(MEM.read_bytes())
    existing = {str(d.get("id")) for d in _rows(ARCH)}
    with ARCH.open("a", encoding="utf-8") as f:
        for d in archived:
            if str(d.get("id")) in existing:
                continue
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    tmp = MEM.with_name(MEM.name + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        for d in new:
            f.write(json.dumps(d, ensure_ascii=False) + "\n")
    tmp.replace(MEM)
    MAN.write_text(json.dumps({
        "ts": time.strftime("%Y-%m-%dT%H:%M:%S"), "backup": bak.name,
        "before": len(rows), "after": len(new),
        "archived": len(archived), "bytes": MEM.stat().st_size,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps({"ok": True, "after_bytes": MEM.stat().st_size,
                      "backup": bak.name}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
