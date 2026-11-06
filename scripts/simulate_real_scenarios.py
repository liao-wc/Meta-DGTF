# -*- coding: utf-8 -*-
"""真实场景批量仿真：从真实 pack 特征采样，配对比较路线策略。"""
import glob, json, random, statistics, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
from dgtf_v2.route_selector import select_next_route
from dgtf_v2.dgtf_oracle import DGTFOracle
from dgtf_v2.oracle_sources import fuse_oracle_sources

packs=[]
for pat in ('outputs/*.packed.json','_audit_tmp/evidence/*.packed.json'):
    packs += glob.glob(str(ROOT/pat))
base=[]
for f in packs:
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    q=str(d.get('question') or '')
    if not q: continue
    base.append({'question':q,'pools':d.get('pools') or {},
                 'state':((d.get('layer_scheduler') or {}).get('state') or {})})
if not base: raise SystemExit('no packs')
print('base scenarios',len(base))
rng=random.Random(20261106); N=10000; scenarios=[]
for i in range(N):
    b=base[rng.randrange(len(base))]
    st=dict(b['state'])
    for k in ('unknown_n','answers1','threads_both'):
        st[k]=max(0,int(st.get(k) or 0)+rng.choice([-1,0,1]))
    scenarios.append({'question':b['question'],'pools':b['pools'],'state':st,'seed':i})
def pack_of(s):
    return {'question':s['question'],'pools':s['pools'],
            'layer_scheduler':{'state':s['state'],'goal':{'reached_end':False}}}
def need_of(s):
    f=fuse_oracle_sources(pack_of(s)); return f['need']
def route_ok(route,need):
    return (route=='descend' and need=='unknown') or (route=='ascend' and need=='construct') or (route.startswith('dialectic') and need in ('integration','complete'))
def run(policy,s,rng):
    pack=pack_of(s); need=need_of(s); hist=[]
    for k in range(5):
        if policy=='heuristic': cand=select_next_route(pack,hist,DEFAULT_CANDIDATES)
        elif policy=='single': cand=DGTFOracle().choose(pack,DEFAULT_CANDIDATES)
        elif policy=='fused': cand=DGTFOracle().choose_fused(pack,DEFAULT_CANDIDATES)
        else: cand=DEFAULT_CANDIDATES[k%4]
        route=cand['route']; hist.append({'route':route})
        if rng.random() < (0.72 if route_ok(route,need) else 0.22):
            return {'success':True,'attempts':k+1}
    return {'success':False,'attempts':5}
metrics={}; raw={}
for pol in ('fixed','heuristic','single','fused'):
    rng=random.Random(20261106); xs=[]
    for s in scenarios:
        r=run(pol,s,rng); xs.append(r)
    raw[pol]=xs
    metrics[pol]={'success_rate':round(sum(x['success'] for x in xs)/N,4),
                  'avg_attempts':round(sum(x['attempts'] for x in xs)/N,3)}
# paired bootstrap fused-heuristic success difference
diffs=[]; rng2=random.Random(7)
for _ in range(5000):
    idx=[rng2.randrange(N) for _ in range(N)]
    a=sum(raw['fused'][i]['success'] for i in idx)/N
    b=sum(raw['heuristic'][i]['success'] for i in idx)/N
    diffs.append(a-b)
diffs.sort(); p=sum(1 for x in diffs if x<=0)/len(diffs)
out={'schema':'dgtf.real_scenario_simulation.v1','n':N,'base_packs':len(base),
     'policies':metrics,'paired_fused_minus_heuristic':{
         'mean':round(statistics.mean(diffs),4),'ci95':[round(diffs[125],4),round(diffs[-125],4)],
         'p_le0':round(p,4)},'note':'真实pack特征采样；配对同一场景；成功率非真实云端结果'}
(ROOT/'docs/real_scenario_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2)[:3000])
