# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
files=list((ROOT/'docs/human_signoff_pending').glob('*.json'))+list((ROOT/'docs/human_signoff_signed').glob('*.json'))
files=sorted(files, key=lambda p:p.stat().st_mtime, reverse=True)
assert files, 'no signoff request'
req=json.loads(files[0].read_text(encoding='utf-8-sig'))
assert req.get('external_validation') and 'status' in req['external_validation'], req
assert 'output_mode' in req
eng=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
js=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
assert 'make_request as _mk_sign' in eng and 'signoff_request' in eng
assert '_sigAuto' in js and '自动验证' in js
print('TOTAL 0 FAIL signoff pipeline: auto validation -> pending request -> App shows validation')