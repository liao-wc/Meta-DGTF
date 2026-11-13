# -*- coding: utf-8 -*-
import subprocess,sys
from pathlib import Path
ROOT=Path('.').resolve()
src=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert '--budget-tier' in src and 'DGTF_OUTER_LOCK' in src and 'QuestionLock' in src
cli=(ROOT/'scripts/run_big_spiral_cli.py').read_text(encoding='utf-8')
assert "DGTF_OUTER_LOCK']='1'" in cli
r=subprocess.run([sys.executable,str(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py'),'--help'],capture_output=True,text=True,encoding='utf-8',errors='replace',stdin=subprocess.DEVNULL,timeout=60)
assert r.returncode==0 and '--budget-tier' in r.stdout, r.stderr[-500:]
print('TOTAL 0 FAIL engine budget-tier argparse + engine-level question lock wired')