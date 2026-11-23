# -*- coding: utf-8 -*-
"""Normalize evidence JSON encodings (UTF-8 BOM / UTF-16) without changing values."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
KEYS = ("docs/app_version_entry_live_latest.json",
        "docs/big_spiral_cli_latest.json",
        "docs/dashboard_readout_live_latest.json",
        "docs/readout_api_live_latest.json",
        "docs/super_agent_eval_latest.json",
        "docs/super_agent_llm_eval_latest.json")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    changed = 0
    for rel in KEYS:
        p = ROOT / rel
        if not p.is_file():
            continue
        raw = p.read_bytes()
        data = None
        for enc in ("utf-8-sig", "utf-16", "utf-8"):
            try:
                data = json.loads(raw.decode(enc))
                break
            except Exception:
                continue
        if data is None:
            print("SKIP unparsable", rel)
            continue
        out = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
        if out.encode("utf-8") != raw:
            changed += 1
            if a.write:
                p.write_text(out, encoding="utf-8")
        print("OK", rel)
    print("changed", changed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
