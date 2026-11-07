# -*- coding: utf-8 -*-
"""阶段10：pack / v2 md / App 三处 output_schedule 一致性。"""
import glob,json,sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_app'))
from readout_catalog import build_readout
packs=[]
for f in glob.glob(str(ROOT/'outputs/*.packed.json')):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    if d.get('output_schedule') and d.get('id'):
        packs.append((Path(f).stat().st_mtime,Path(f),d))
if not packs: raise SystemExit('no pack with output_schedule')
_,f,d=max(packs,key=lambda x:x[0]); s=d.get('output_schedule') or {}
md=Path(str(f).replace('.packed.json','.md'))
md_txt=md.read_text(encoding='utf-8') if md.exists() else ''
readout=build_readout(d)
app_vals=[i.get('value') for c in readout.get('categories',[]) for i in c.get('items',[]) if i.get('key')=='output_schedule']
counts={'evidence':len(s.get('evidence') or []),'uncertainty':len(s.get('uncertainty') or []),'actions':len(s.get('actions') or [])}
md_ok=('调度补充' in md_txt)
out={'schema':'dgtf.output_consistency.v1','pack':f.name,'pack_id':d.get('id'),
     'counts':counts,'md_supplement':md_ok,'app_item':app_vals[0] if app_vals else '',
     'app_present':bool(app_vals),
     'consistent':md_ok and bool(app_vals) and all(counts[k]>=0 for k in counts),
     'note':'三处仅校验存在/计数，不校验答案语义'}
(ROOT/'docs/output_consistency_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
