# -*- coding: utf-8 -*-
"""阶段14：输出模式外部评审包（10例，标签留空）。"""
import csv,glob,json,sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.output_scheduler import dispatch
def cur(d):
    for k in ('answer_summary','standalone_answer','answer'):
        v=d.get(k)
        if isinstance(v,dict): v=v.get('answer') or v.get('content') or v.get('text')
        if str(v or '').strip(): return str(v).strip()
    return ''
byid={}
for f in glob.glob(str(ROOT/'outputs/*.packed.json')):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    if d.get('id'): byid[d['id']]=d
cases=json.loads((ROOT/'docs/real_n20_success_matrix_latest.json').read_text(encoding='utf-8'))['cases'][:10]
cols=['case_id','question','current_v2','hybrid','full','replace',
      'label_current','label_hybrid','label_full','label_replace']
rows=[]
for c in cases:
    d=byid.get(c['id']) or {}
    rows.append({'case_id':c['id'],'question':d.get('question') or c.get('question'),
                 'current_v2':cur(d),'hybrid':dispatch(d,'hybrid')['answer'],
                 'full':dispatch(d,'full')['answer'],'replace':dispatch(d,'replace')['answer'],
                 'label_current':'','label_hybrid':'','label_full':'','label_replace':''})
out=ROOT/'docs/output_mode_review_pack.csv'
with out.open('w',encoding='utf-8-sig',newline='') as f:
    w=csv.DictWriter(f,fieldnames=cols); w.writeheader(); w.writerows(rows)
meta={'schema':'dgtf.output_mode_review_pack.v1','n':len(rows),'columns':cols,
      'labels':'blank; human/AI blind labels not provided',
      'note':'用于外部评审四种输出模式；不得把空标签当通过'}
(ROOT/'docs/output_mode_review_pack_meta.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'n':len(rows),'csv':str(out),'labels':'blank'},ensure_ascii=False))
