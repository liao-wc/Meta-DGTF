# -*- coding: utf-8 -*-
import json, os, sys, tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
td=Path(tempfile.mkdtemp()); kp=td/'knowledge.jsonl'
lines=[]
for i in range(5):
    lines.append(json.dumps({'query':'规则 创新','content':f'规则通过许可时点影响创新 证据{i}','url':f'http://e/{i}'},ensure_ascii=False))
kp.write_text('\n'.join(lines)+'\n',encoding='utf-8'); os.environ['DGTF_KNOWLEDGE_PATH']=str(kp)
from dgtf_v2.big_spiral_runner import BigSpiralRunner
from dgtf_v2.route_selector import select_dgtf_oracle_fused
seen=[]
def fake_route(cand):
    seen.append(cand.get('route'))
    st={'unknown_n':4,'answers1':0,'threads_both':0}
    stop=(len(seen)>=2)
    return {'question':cand.get('question'),'route':cand.get('route'),
            'pools':{'1':{'sub_questions':[{'question':'规则如何影响创新？','weight':1,'decidability':'partial'}]}},
            'layer_scheduler':{'state':st},'solve_decision':{'stop':stop,'paused':False,'reason':'test'}}
r=BigSpiralRunner(fake_route,selector=select_dgtf_oracle_fused,max_attempts=2).run('规则如何影响创新？')
row=r['tried']
out={'schema':'dgtf.probe_route_change.v1','attempts':r['attempts'],
     'routes':[x['route'] for x in row],'oracle_actions':[x.get('oracle_action') for x in row],
     'probe_hits':[(x.get('oracle_probe') or {}).get('n') for x in row],
     'route_changed':row[0]['route']!=row[-1]['route'],'note':'BigSpiralRunner端到端：probe命中后路线变化'}
(ROOT/'docs/probe_route_change_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=False,indent=2))
