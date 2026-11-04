# -*- coding: utf-8 -*-
from __future__ import annotations
import json, subprocess, sys
from pathlib import Path
ROOT=Path('.').resolve()
f=max(ROOT.glob('outputs/20261105_005909_*.packed.json'))
r=subprocess.run([sys.executable,'scripts/standalone_synthesize.py','--packed',str(f)],
                 capture_output=True,text=True,encoding='utf-8')
assert r.returncode==0, (r.stdout,r.stderr)
d=json.loads(r.stdout)
assert d['mode']=='dry-run' and d['material_n']>=3, d
assert d['prompt_chars']>100, d
print('TOTAL 0 FAIL')
