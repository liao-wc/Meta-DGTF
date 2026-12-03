# -*- coding: utf-8 -*-
"""Summarize repair receipts for audit."""
from __future__ import annotations
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import lesson_remediation as lr  # noqa: E402
OUT = ROOT / 'docs' / 'reports' / 'repair_receipts_latest.json'

def main() -> int:
    rows = lr.receipts(500)
    rep = {'schema': 'dgtf.repair_receipts_report.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'total': len(rows),
           'verified': sum(1 for r in rows if r.get('verified')),
           'resolved': sum(1 for r in rows if r.get('status') == 'resolved'),
           'receipts': rows[-50:]}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps({k: rep[k] for k in ('total', 'verified', 'resolved')},
                     ensure_ascii=False))
    return 0

if __name__ == '__main__':
    sys.exit(main())
