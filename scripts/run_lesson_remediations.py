# -*- coding: utf-8 -*-
"""Process open failure-lesson remediations locally and report."""
from __future__ import annotations
import json, sys, time
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from dgtf_engine.sa import lesson_remediation as lr  # noqa: E402
OUT = ROOT / 'docs' / 'reports' / 'lesson_remediation_latest.json'

def main() -> int:
    out = lr.run_pending()
    rep = {'schema': 'dgtf.lesson_remediation.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'), **out}
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    print(json.dumps(rep, ensure_ascii=False, indent=1)[:4000])
    return 0 if out.get('ok') else 2

if __name__ == '__main__':
    sys.exit(main())
