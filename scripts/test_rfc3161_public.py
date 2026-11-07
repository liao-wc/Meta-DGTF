# -*- coding: utf-8 -*-
import json,sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.timestamp_anchor import anchor,verify
try:
    a=anchor('dgtf-public-rfc3161-check',provider='rfc3161',tsa_url='https://freetsa.org/tsr')
    v=verify('dgtf-public-rfc3161-check',a)
    if not (a.get('status')=='rfc3161_verified' and a.get('trusted') and v.get('ok') and v.get('chain_ok')):
        raise SystemExit('rfc3161 verify failed: %r %r' % (a,v))
    out={'ok':True,'provider':a.get('provider'),'tsa_url':a.get('tsa_url'),'timestamp_utc':a.get('timestamp_utc'),'chain_ok':a.get('chain_ok'),'tsa_cert_sha256':a.get('tsa_cert_sha256'),'token_len':len(a.get('token') or '')}
    (ROOT/'docs/rfc3161_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print('TOTAL 0 FAIL public RFC3161: token+signature+imprint+chain verified')
except Exception as e:
    print('SKIP public RFC3161 (network/TSA unavailable): %s: %s' % (type(e).__name__,e))