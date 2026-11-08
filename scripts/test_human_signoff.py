# -*- coding: utf-8 -*-
import os,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
_UD=Path(tempfile.mkdtemp()); os.environ['DGTF_USERS_PATH']=str(_UD/'users.json')
os.environ.setdefault('DGTF_TSA_PROVIDER','mock')
from dgtf_v2.human_signoff import make_request,sign,lookup,list_requests
td=Path(tempfile.mkdtemp()); pend=td/'pending'; sgn=td/'signed'; led=td/'ledger.json'; keydir=td/'keys'
req=make_request({'id':'r1','question':'q','answer_summary':{'answer':'a','answer_source':'native_at_stop','answer_status':'partial_at_stop'},
                   'answer_hierarchy':{'schema':'dgtf.answer_hierarchy.v1','trace_n':2,'sublayers':{'0':{'status':'completed'}}},
                   'route':['0','1'],'solve_decision':{'stop':False,'route_end_reached':False}},pending_dir=pend)
assert req['status']=='pending' and (pend/'r1.json').is_file(), req
assert 'answer_excerpt' in req and req['answer_excerpt']=='a', req
assert req['answer_source']=='native_at_stop' and req['answer_hierarchy']['schema']=='dgtf.answer_hierarchy.v1', req
r=sign(req,'reviewer-1','partial','人评',led,pending_dir=pend,signed_dir=sgn,password='secret1',key_dir=keydir)
assert r['authority']=='human_signoff' and lookup('r1',led)['label']=='partial'
assert not (pend/'r1.json').exists() and (sgn/'r1.json').is_file()
assert r.get('signature',{}).get('alg')=='ed25519-human', r
assert r.get('answer_hierarchy',{}).get('schema')=='dgtf.answer_hierarchy.v1', r
assert r.get('answer_source')=='native_at_stop', r
assert r.get('human_quality')=='human_partial' and r.get('human_ready') is False, r
assert (r.get('trusted_timestamp') or {}).get('provider')=='mock', r
assert r.get('signature',{}).get('reviewer_hash'), r
lists=list_requests(pend,sgn); assert not lists['pending'] and lists['signed'][0]['label']=='partial', lists
try: sign(req,'','solved',led,pending_dir=pend,signed_dir=sgn,password='secret1',key_dir=keydir); raise SystemExit('should reject')
except ValueError: pass
try: sign(req,'x','maybe',led,pending_dir=pend,signed_dir=sgn,password='secret1',key_dir=keydir); raise SystemExit('should reject')
except ValueError: pass
try: sign(req,'x','solved',led,pending_dir=pend,signed_dir=sgn,key_dir=keydir); raise SystemExit('should reject')
except ValueError: pass
req2=make_request({'id':'r2','question':'q2','answer_summary':{'answer':'b'}},pending_dir=pend)
r2=sign(req2,'reviewer-2','solved','',led,pending_dir=pend,signed_dir=sgn,password='otherpass',key_dir=keydir)
assert r2.get('signature',{}).get('key_id') != r.get('signature',{}).get('key_id'), (r,r2)
assert r2.get('human_quality')=='human_verified' and r2.get('human_ready') is True, r2
assert len(list(keydir.glob('*.json')))==2, list(keydir.glob('*.json'))
print('TOTAL 0 FAIL human signoff: pending/signed classified on disk, reviewer/label validated')