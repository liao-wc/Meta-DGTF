# -*- coding: utf-8 -*-
import json,sys
from pathlib import Path
ROOT=Path('.').resolve()
rows=json.loads((ROOT/'docs/human_signoff_ledger.json').read_text(encoding='utf-8'))
ann=json.loads((ROOT/'docs/signoff_signature_annotations.json').read_text(encoding='utf-8'))
m=ann.get('records') or {}
assert len(rows)>=4 and len(m)==3, (len(rows),len(m))
for r in rows[:3]:
    rid=r.get('run_id'); assert rid in m, rid
    assert m[rid]['type']=='app-signed', m[rid]
    assert (r.get('signature') or {}).get('alg')=='ed25519', r.get('signature')
assert 'signer_type' not in rows[0], 'legacy row must not be mutated'
for r in rows[3:]:
    assert (r.get('signature') or {}).get('alg')=='ed25519-human', r.get('signature')
    assert r.get('signer_type')=='human'
print('TOTAL 0 FAIL app-signed annotation: 3 legacy records mapped, ledger unchanged')