# -*- coding: utf-8 -*-
import sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.human_signoff import make_request,sign,lookup
td=Path(tempfile.mkdtemp())/'ledger.json'
req=make_request({'id':'r1','question':'q','answer_summary':{'answer':'a'}})
assert req['status']=='awaiting_human' and req['authority']=='human_signoff', req
r=sign(req,'reviewer-1','partial','人评',td)
assert r['authority']=='human_signoff' and lookup('r1',td)['label']=='partial'
try: sign(req,'','solved',ledger_path=td); raise SystemExit('should reject')
except ValueError: pass
try: sign(req,'x','maybe',ledger_path=td); raise SystemExit('should reject')
except ValueError: pass
print('TOTAL 0 FAIL human signoff: request/sign/lookup, reviewer and label validated')