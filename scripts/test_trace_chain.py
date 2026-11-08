# -*- coding: utf-8 -*-
import os,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
_UD=Path(tempfile.mkdtemp()); os.environ['DGTF_USERS_PATH']=str(_UD/'users.json')
os.environ.setdefault('DGTF_TSA_PROVIDER','mock')
from dgtf_v2.human_signoff import make_request,sign
from dgtf_v2.provenance import artifact_provenance
td=Path(tempfile.mkdtemp()); led=td/'ledger.json'; pend=td/'p'; sgn=td/'s'; keydir=td/'keys'
assert artifact_provenance({}, 'run_x').get('run_id')=='run_x'
tr={'run_id':'run_a','md_sha256':'m1','packed_sha256':'p1'}
req=make_request({'id':'run_a','question':'q','answer_summary':{'answer':'a'},'artifact_trace':tr},pending_dir=pend)
assert req.get('artifact_trace')==tr, req
r1=sign(req,'rev','partial',ledger_path=led,pending_dir=pend,signed_dir=sgn,password='secret1',key_dir=keydir)
assert r1.get('record_hash') and r1.get('prev_hash')=='' and r1.get('artifact_trace')==tr, r1
req2=make_request({'id':'run_b','question':'q2','answer_summary':{'answer':'b'}},pending_dir=pend)
r2=sign(req2,'rev','unsolved',ledger_path=led,pending_dir=pend,signed_dir=sgn,password='secret1',key_dir=keydir)
assert r1.get('signature',{}).get('alg')=='ed25519-human', r1
assert r2['prev_hash']==r1['record_hash'] and r2['record_hash']!=r1['record_hash'], (r1,r2)
eng=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 'artifact_trace' in eng and 'md_sha256' in eng and 'trace.json' in eng
print('TOTAL 0 FAIL strong trace: run_id, artifact sha, signoff chain prev/record hash')