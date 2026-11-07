# -*- coding: utf-8 -*-
import os,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
os.environ['DGTF_USERS_PATH']=str(Path(tempfile.mkdtemp())/'users.json')
from dgtf_v2.users import add_user,list_users,is_active_reviewer,set_enforce
u=add_user('alice','Alice',['reviewer'])
assert is_active_reviewer('alice') and list_users()
set_enforce(True)
assert is_active_reviewer('alice')
print('TOTAL 0 FAIL multi-user registry: add/list/active reviewer/enforce toggle')