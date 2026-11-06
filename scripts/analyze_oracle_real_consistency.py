# -*- coding: utf-8 -*-
"""真实 pack 上：来源预测 vs 实际执行路线族（非真值，仅一致性）。"""
import glob, json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.oracle_sources import fuse_oracle_sources
def fam_need(need):
    return 'dialectic' if need in ('integration','complete') else ('descend' if need=='unknown' else 'ascend')
def actual_family(d):
    ls=d.get('layer_scheduler') or {}; ex=[str(x) for x in (ls.get('executed_layers') or [])]
    if not ex: ex=[str(x.get('layer')) for x in (ls.get('trace') or []) if isinstance(x,dict) and x.get('action')=='executed']
    if 'both' in ex or 'all' in ex: return 'dialectic'
    if ex and ex[0]=='0': return 'ascend'
    if ex and ex[0]=='1' and ex[-1]=='0': return 'descend'
    if ex and ex[-1]=='0': return 'descend'
    return ''
rows=[]
for f in glob.glob(str(ROOT/'outputs/*.packed.json'))+glob.glob(str(ROOT/'_audit_tmp/evidence/*.packed.json')):
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    af=actual_family(d)
    if not af: continue
    try: src=fuse_oracle_sources(d)
    except Exception: continue
    hints={x.get('source'):fam_need(x.get('need')) for x in (src.get('sources') or []) if isinstance(x,dict)}
    if not hints: continue
    rows.append({'actual':af,'hints':hints,'fused':fam_need(src.get('need'))})
n=len(rows)
out={'schema':'dgtf.oracle_real_consistency.v1','n':n,
     'note':'实际路线族不是外部真值，只衡量来源与引擎实际走法的一致性'}
for s in ('question','decidability','runtime'):
    vals=[r for r in rows if s in r['hints']]
    out[s]={'n':len(vals),'agreement':round(sum(r['hints'][s]==r['actual'] for r in vals)/len(vals),4)} if vals else {'n':0,'agreement':None}
out['fused']={'n':n,'agreement':round(sum(r['fused']==r['actual'] for r in rows)/n,4)}
(ROOT/'docs/oracle_real_consistency_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
