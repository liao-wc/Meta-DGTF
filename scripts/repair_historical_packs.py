# -*- coding: utf-8 -*-
"""修复全部历史失败包：I5补元数据，I6补未ready原因；原始保留，修复副本另存。"""
import copy, glob, json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.view_metadata import fill_missing_view_metadata
from dgtf_v2.formal.dgtf_core import validate_pack
outdir=ROOT/'_audit_tmp/history_repaired'; outdir.mkdir(parents=True,exist_ok=True)
files=sorted(set(glob.glob(str(ROOT/'outputs/*.packed.json'))+glob.glob(str(ROOT/'_audit_tmp/evidence/*.packed.json'))))
rows=[]; repaired=0; unfixable=[]
for f in files:
    p=Path(f)
    try: d=json.loads(p.read_text(encoding='utf-8'))
    except Exception: continue
    v=validate_pack(d); hard=v.get('hard_failures') or []
    if not hard:
        rows.append({'pack':p.name,'before':[]}); continue
    c=copy.deepcopy(d); notes=[]
    if 'I5' in hard:
        c=fill_missing_view_metadata(c); notes.append('I5:fill decision_trace/view rounds+stop')
    if 'I6' in hard:
        q=c.setdefault('quality',{})
        if not str(q.get('answer_ready_reason') or '').strip():
            q['answer_ready_reason']='历史包修复：verified 但未 ready；原因保留为历史未记录（不伪造自然完成）'
            notes.append('I6:add answer_ready_reason')
    c['history_repair']={'schema':'dgtf.history_repair.v1','from':p.name,'notes':notes,
                         'originals_retained':True}
    v2=validate_pack(c); hard2=v2.get('hard_failures') or []
    (outdir/p.name).write_text(json.dumps(c,ensure_ascii=False,indent=2),encoding='utf-8')
    rows.append({'pack':p.name,'before':hard,'after':hard2,'notes':notes})
    if hard2: unfixable.append({'pack':p.name,'hard':hard2})
    else: repaired+=1
out={'schema':'dgtf.history_repair_audit.v1','n_total':len(rows),
     'n_initial_fail':sum(1 for r in rows if r['before']),
     'n_repaired':repaired,'n_unfixable':len(unfixable),
     'unfixable':unfixable[:20],'rows':rows,
     'note':'原始包保留；修复副本在_audit_tmp/history_repaired；I6原因不伪造自然完成'}
(ROOT/'docs/history_repair_audit_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n_total','n_initial_fail','n_repaired','n_unfixable')},ensure_ascii=False))
for x in unfixable[:10]: print('UNFIX',x)
