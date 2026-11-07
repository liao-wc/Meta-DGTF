# -*- coding: utf-8 -*-
import sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.human_crypto import create_key,sign_dict_human,verify_dict,reviewer_path
td=Path(tempfile.mkdtemp()); kd=td/'keys'
row={'run_id':'r','reviewer':'AL','label':'solved'}
sig=sign_dict_human(row,'passA123',path=reviewer_path('AL',kd))
assert verify_dict(row,sig) is True, sig
bad=dict(row); bad['reviewer']='other'
assert verify_dict(bad,sig) is False, 'reviewer binding failed'
sig2=sign_dict_human({'run_id':'r','reviewer':'BOB','label':'partial'},'passB123',path=reviewer_path('BOB',kd))
assert sig['key_id'] != sig2['key_id']
assert len(list(kd.glob('*.json')))==2, list(kd.glob('*.json'))
print('TOTAL 0 FAIL per-reviewer keys: separate keys, reviewer-bound signatures')