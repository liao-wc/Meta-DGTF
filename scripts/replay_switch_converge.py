# -*- coding: utf-8 -*-
"""真实 pack 回放：checkpoint 真实包 → 状态换路 → 收敛真实包。"""
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.big_spiral_runner import BigSpiralRunner, DEFAULT_CANDIDATES
from dgtf_v2.route_selector import select_next_route
from dgtf_v2.solve_contract import decide_stop

def load(rel):
    return json.loads((ROOT/rel).read_text(encoding='utf-8'))

def decision(d):
    q=d.get('quality') or {}; g=(d.get('layer_scheduler') or {}).get('goal') or {}
    ans=str((q.get('answer_summary') or {}).get('answer') or '')
    return decide_stop(d.get('route_answer_audit'),d.get('thesis_audit'),ans,
                       bool(q.get('answer_ready')),False,bool(g.get('reached_end')),
                       bool(d.get('paused')),bool((d.get('budget') or {}).get('hard_it')))
first=load('_audit_tmp/evidence/20261105_172148_如何理解创造与秩序的关系.packed.json')
second=load('outputs/20261105_173812_如何理解创造与秩序的关系.packed.json')
first['solve_decision']=decision(first); second['solve_decision']=decision(second)
packs=[first,second]; calls=[]
def run(c):
    calls.append(c)
    d=packs[min(len(calls)-1,len(packs)-1)]
    return d
res=BigSpiralRunner(run,DEFAULT_CANDIDATES,max_attempts=3,selector=select_next_route).run('如何理解创造与秩序的关系？')
out={'schema':'dgtf.big_spiral_switch_converge_replay.v1','live':False,
     'result':res,'first_decision':first['solve_decision'],
     'second_decision':second['solve_decision'],
     'note':'真实 pack 回放，非新真云调用：attempt1 真实 checkpoint，attempt2 真实收敛包'}
(ROOT/'docs/big_spiral_switch_converge_replay_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'stop':res['stop'],'attempts':res['attempts'],
 'routes':[x['route'] for x in res['tried']],
 'd1':first['solve_decision'].get('reason'),'d2':second['solve_decision'].get('reason')},ensure_ascii=False,indent=2))
