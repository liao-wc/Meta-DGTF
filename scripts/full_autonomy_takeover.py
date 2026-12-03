# -*- coding: utf-8 -*-
"""Start a full-autonomy project takeover mission."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from dgtf_engine.sa import full_autonomy  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--goal", default="")
    ap.add_argument("--max-wall", type=float, default=1800)
    ap.add_argument("--no-worker", action="store_true")
    ap.add_argument("--status", action="store_true")
    a = ap.parse_args()
    if a.status:
        print(json.dumps(full_autonomy.status(ROOT), ensure_ascii=False, indent=1))
        return 0
    row = full_autonomy.start_takeover(
        a.goal, project_root=ROOT, max_wall=a.max_wall,
        start_worker=not a.no_worker)
    print(json.dumps({"ok": True, "mission": row,
                      "mode": "full_autonomy"}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
