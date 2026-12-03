# -*- coding: utf-8 -*-
"""Snapshot offline SWE case tests into tracked docs/reports/swe_cases."""
import json
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORK = ROOT / "dgtf_memory" / "evals" / "work"
DEST = ROOT / "docs" / "reports" / "swe_cases"


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    DEST.mkdir(parents=True, exist_ok=True)
    cases = sorted(WORK.glob("swe_*_case"))
    manifest = []
    copied = 0
    for cd in cases:
        files = sorted([p for p in cd.glob("test_*.py")] +
                       [p for p in cd.glob("probe_*.py")] +
                       [p for p in cd.glob("*.json")])
        if not files:
            continue
        out = DEST / cd.name
        out.mkdir(parents=True, exist_ok=True)
        rels = []
        for f in files:
            dst = out / f.name
            if not dst.is_file() or dst.read_bytes() != f.read_bytes():
                shutil.copy2(f, dst)
                copied += 1
            rels.append(str(dst.relative_to(ROOT)))
        manifest.append({"case": cd.name, "files": rels})
    data = {"schema": "dgtf.swe_cases.snapshot.v1",
            "ts": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "cases": len(manifest), "copied": copied,
            "rows": manifest}
    (DEST / "SNAPSHOT_MANIFEST.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8")
    print(json.dumps({"ok": True, "cases": len(manifest),
                      "copied": copied, "dest": str(DEST)},
                     ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
