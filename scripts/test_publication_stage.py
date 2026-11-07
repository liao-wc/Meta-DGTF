# -*- coding: utf-8 -*-
import json,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.publication import stage_artifacts,publish
td=Path(tempfile.mkdtemp()); md=td/'x.md'; pk=td/'x.packed.json'; outmd=td/'out.md'; outpk=td/'out.packed.json'
md.write_text('# x',encoding='utf-8'); pk.write_text(json.dumps({'provenance':{'git_sha':'abc'},'oracle_panel':{'action':'select'}}),encoding='utf-8')
st=stage_artifacts(md,pk,td/'staging'); assert st['staged'] is True
res=publish(st,outmd,outpk)
assert res['published'] is True and outmd.is_file() and outpk.is_file(), res
print('TOTAL 0 FAIL staged publication: stage -> audit pass -> publish')