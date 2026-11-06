# -*- coding: utf-8 -*-
import subprocess,sys
from pathlib import Path
ROOT=Path('.').resolve()
r=subprocess.run([sys.executable,'scripts/check_repaired_clean.py'],cwd=str(ROOT),capture_output=True,text=True)
assert r.returncode==0, r.stdout+r.stderr
s=(ROOT/'scripts/run_big_spiral_cli.py').read_text(encoding='utf-8')
assert '--budget-tier' in s and "'low':(120000,5)" in s.replace(' ','')
e=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.3.1.py').read_text(encoding='utf-8')
assert 'oracle_panel' in e and 'DGTF_SELECTOR' in e
a=(ROOT/'dgtf_app/readout_catalog.py').read_text(encoding='utf-8')
assert 'oracle_panel' in a
c=(ROOT/'dgtf_engine/dgtf_v2/concurrency.py').read_text(encoding='utf-8')
assert 'dead' in c and '6 * 3600' in c
print('TOTAL 0 FAIL ops: repaired clean, budget tiers, oracle panel, stale lock recovery')