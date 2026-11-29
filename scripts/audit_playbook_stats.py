# -*- coding: utf-8 -*-
"""Aggregate playbook preflight / rejection audit stats."""
from __future__ import annotations
import json, sys
from collections import Counter
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent

def main() -> int:
    p = ROOT / "dgtf_memory" / "action_audit" / "audit.jsonl"
    total = ok = rejected = 0
    bg = fg = 0
    rules, errors = Counter(), Counter()
    if p.is_file():
        for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                r = json.loads(line)
            except Exception:
                continue
            if r.get("event") != "playbook_preflight":
                continue
            total += 1
            if r.get("ok"):
                ok += 1
            else:
                rejected += 1
            if str(r.get("path") or "") == "background":
                bg += 1
            elif str(r.get("path") or "") == "foreground":
                fg += 1
            rules[str(r.get("rule") or "?")] += 1
            for e in r.get("errors") or []:
                errors[str(e)[:120]] += 1
    out = {"schema": "meta_dgtf.playbook_stats.v1",
           "preflight_total": total, "ok": ok, "rejected": rejected,
           "reject_rate": (round(rejected / total, 4) if total else 0.0),
           "background": bg, "foreground": fg,
           "background_rate": (round(bg / (bg + fg), 4)
                               if (bg + fg) else 0.0),
           "top_rules": rules.most_common(15),
           "top_errors": errors.most_common(15)}
    dst = ROOT / "docs" / "reports" / "tool_playbook_stats_20261129.json"
    dst.write_text(json.dumps(out, ensure_ascii=False, indent=1),
                   encoding="utf-8")
    print(json.dumps({k: out[k] for k in ("preflight_total", "ok",
                                          "rejected", "reject_rate",
                                          "background_rate")},
                     ensure_ascii=False))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
