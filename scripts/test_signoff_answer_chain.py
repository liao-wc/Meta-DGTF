# -*- coding: utf-8 -*-
import json, sys, tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.human_signoff import make_request
pack=json.loads((ROOT/'outputs/_e2e_local/20261108_090318_Arobetakes2bolts.packed.json').read_text(encoding='utf-8'))
req=make_request(pack,pending_dir=Path(tempfile.mkdtemp()),persist=False)
ev=req.get('external_validation') or {}
assert len(str(req.get('answer_excerpt') or ''))>0, 'answer excerpt still empty'
assert req.get('answer_sha') and req.get('answer_sha')!='da39a3ee5e6b4b0d'
assert ev.get('external_validation_completed') is True
assert (ev.get('guardian') or {}).get('status') in ('pass','partial','fail')
assert (ev.get('guardian') or {}).get('self_eval',{}).get('label') in ('solved','partial','unsolved')
eng=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 0 <= eng.find('enrich_oracle_panel') < eng.find('make_request as _mk_sign')
audit=json.loads((ROOT/'docs/link_audit_latest.json').read_text(encoding='utf-8'))
assert audit.get('bridge_before_signoff') and audit.get('external_completed')
assert audit.get('ledger_n',0)>=7 and audit.get('signed_090306',{}).get('signature')
print('TOTAL 0 FAIL chain: external validation -> guardian -> human signoff; answer excerpt bound')
