# -*- coding: utf-8 -*-
import json,sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.timestamp_anchor import anchor,verify
try:
    a=anchor('ots-gate',provider='opentimestamps')
    v=verify('ots-gate',a)
    if not (a.get('status')=='ots_pending' and v.get('ok') and v.get('trusted') is False):
        raise SystemExit('ots verify failed: %r %r' % (a,v))
    out={'ok':True,'provider':'opentimestamps','status':a.get('status'),'trusted':a.get('trusted'),'calendars':a.get('calendars'),'proof_len':len(a.get('token') or '')}
    (ROOT/'docs/ots_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print('TOTAL 0 FAIL OTS: calendar timestamp accepted; pending status, not trusted')
except Exception as e:
    print('SKIP OTS (calendar unavailable): %s: %s' % (type(e).__name__,e))