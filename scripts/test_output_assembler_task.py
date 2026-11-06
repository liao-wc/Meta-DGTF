# -*- coding: utf-8 -*-
import json,subprocess,sys
from pathlib import Path
ROOT=Path('.').resolve()
m=json.loads((ROOT/'docs/output_assembler_task_manifest.json').read_text(encoding='utf-8'))
assert m['schema']=='dgtf.output_assembler_task.v1'
assert [x['id'] for x in m['stages']]==['M0','M1','M2','M3','M4']
assert m['stages'][0]['status']=='done'
assert m['baseline']['retention_mean']==0.355
assert (ROOT/'docs/输出装配器_自动化任务_v1.md').is_file()
r=subprocess.run([sys.executable,'scripts/run_output_assembler_task.py','--status'],cwd=str(ROOT),capture_output=True,text=True)
assert r.returncode==0 and 'M0' in r.stdout and 'M4' in r.stdout, r.stderr
print('TOTAL 0 FAIL output assembler automation task manifest/status/5 stages')
