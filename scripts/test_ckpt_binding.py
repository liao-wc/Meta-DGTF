# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.ckpt_binding import bind_resume_ckpt
packs=sorted((ROOT/'outputs').glob('*宇宙为什么存在.packed.json'),key=lambda p:p.stat().st_mtime,reverse=True)
paused=[json.loads(p.read_text(encoding='utf-8')) for p in packs]
paused=[d for d in paused if d.get('paused') and d.get('id')]
assert paused, 'no paused pack'
d=paused[0]
ck=bind_resume_ckpt(d,ROOT/'outputs/_run_ckpt')
assert ck and Path(ck).is_file() and Path(ck).stem==d['id'], (d['id'],ck)
# 错问题必须拒绝
bad=dict(d); bad['question']='别的问题？'
assert bind_resume_ckpt(bad,ROOT/'outputs/_run_ckpt')=='', 'question mismatch not rejected'
# 缺 id 必须拒绝
assert bind_resume_ckpt({'question':d['question']},ROOT/'outputs/_run_ckpt')==''
print('TOTAL 0 FAIL ckpt binding by pack id+question, not mtime')
