# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
f=json.loads((ROOT/'docs/final_acceptance_packet_latest.json').read_text(encoding='utf-8'))
assert f.get('status') in ('awaiting_human_signoff','human_signed_solved','human_signed_partial','human_signed_unsolved','human_signed_rejected'), f.get('status')
assert len(f.get('pending') or [])>=1
assert (f.get('gate') or {}).get('pass')>=378
assert (f.get('package') or {}).get('sha256')
b=json.loads((ROOT/'docs/final_acceptance_binding_latest.json').read_text(encoding='utf-8'))
assert b.get('pending_bound')==len(f.get('pending') or []), b
assert (f.get('recommended_candidate') or {}).get('question')=='规则如何影响创新？'
assert (f.get('signed_final_candidate') or {}).get('label') in ('solved','partial','unsolved','rejected')
assert b.get('packet_sha256')==(f.get('package') or {}).get('sha256')
js=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
srv=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert '_sigFinalAcceptanceHtml' in js and '最终验收包' in js
assert '"final_acceptance"' in srv
print('TOTAL 0 FAIL final acceptance packet + binding + App card')
