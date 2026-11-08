# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
g=json.loads((ROOT/'docs/external_guardian_latest.json').read_text(encoding='utf-8'))
latest=g.get('latest') or {}
assert latest.get('status') in ('pass','partial','fail'), latest
assert latest.get('authority')=='dsh_agent_guardian'
assert (latest.get('self_eval') or {}).get('label') in ('solved','partial','unsolved'), latest.get('self_eval')
run=latest.get('run_id')
assert run
# guardian 完成后才创建人类签署请求
reqs=[]
for d in ('docs/human_signoff_pending','docs/human_signoff_signed'):
    for f in (ROOT/d).glob('*.json'):
        try:
            x=json.loads(f.read_text(encoding='utf-8'))
            if str(x.get('run_id') or '')==str(run): reqs.append(x)
        except Exception: pass
assert reqs, 'guardian-completed run has no human request'
ui=json.loads((ROOT/'docs/external_guardian_selfeval_ui_latest.json').read_text(encoding='utf-8'))
assert ui.get('ok') and ui.get('signoff_detail') is True
eng=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
assert 'external_guardian_not_completed' in eng
print('TOTAL 0 FAIL external guardian: three validations aggregate, then human signoff; App page shows guardian')
