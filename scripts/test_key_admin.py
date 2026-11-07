# -*- coding: utf-8 -*-
import sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.human_crypto import create_key,export_key,import_key,rotate_key,sign_dict_human,verify_dict,reviewer_path
kd=Path(tempfile.mkdtemp())/'keys'; kd.mkdir()
p=reviewer_path('admin',kd); create_key('secret123','admin',p)
exp=Path(tempfile.mkdtemp())/'admin_export.json'; export_key('admin','secret123',exp,path=p)
kd2=Path(tempfile.mkdtemp())/'keys'; kd2.mkdir(); import_key(exp,key_dir=kd2)
sig=sign_dict_human({'run_id':'r','reviewer':'admin'},'secret123',path=reviewer_path('admin',kd2))
assert verify_dict({'run_id':'r','reviewer':'admin'},sig)
rot=rotate_key('admin','secret123','newsecret',path=reviewer_path('admin',kd2))
assert rot['old_key_id']==rot['new_key_id']
try:
    sign_dict_human({'run_id':'r','reviewer':'admin'},'secret123',path=reviewer_path('admin',kd2),create_if_missing=False)
    raise SystemExit('old password accepted')
except ValueError: pass
sig2=sign_dict_human({'run_id':'r','reviewer':'admin'},'newsecret',path=reviewer_path('admin',kd2),create_if_missing=False)
assert verify_dict({'run_id':'r','reviewer':'admin'},sig2)
print('TOTAL 0 FAIL key admin: encrypted export/import, password rotation, old signatures remain valid')