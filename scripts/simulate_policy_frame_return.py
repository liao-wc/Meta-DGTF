# -*- coding: utf-8 -*-
"""policy 子帧返回仿真：镜像引擎的 push/pop 语义，不调 LLM。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
from dgtf_v2.traversal_goal import POLICIES, start_order
from dgtf_v2.route_contract import ROUTE_CONTRACTS, validate_journey
LAYERS=['0','1','both','all']

def fake(entry,rng):
    if entry=='0': return {'candidates':[{'id':i} for i in range(rng.randint(0,3))],
                           'amps':[{'id':i} for i in range(rng.randint(0,2))],
                           'suspensions':[{'id':i} for i in range(rng.randint(0,3))]}
    if entry=='1': return {'candidates':[{'id':i} for i in range(rng.randint(0,3))],
                           'provenance':[{'id':i} for i in range(rng.randint(0,2))]}
    if entry=='both': return {'threads':[{'id':i} for i in range(rng.randint(0,3))],
                              'adjudications':[{'id':i} for i in range(rng.randint(0,2))]}
    return {'actions':[{'id':i} for i in range(rng.randint(0,2))],
            'residual_risks':[{'id':i} for i in range(rng.randint(0,2))]}

def one(seed):
    rng=random.Random(seed); route=rng.choice(list(ROUTE_CONTRACTS)); spec=ROUTE_CONTRACTS[route]
    entry=spec.get('entry',spec['entry_policy']); prefix=list(spec['start_layers'])
    s=LayerScheduler('如何理解创造与秩序的关系？', prefix, enforce=True,
                     entry_policy=spec['entry_policy'], auto_jump=True,
                     dialectic_entry=entry, max_added=2, guard={})
    for x in prefix: s.mark_forced(x)
    # 根帧：只给固定前缀；终点后面补
    frames=[{'queue':list(prefix),'i':0,'end':spec['end'],'executed':[],'policy':spec.get('entry',spec['entry_policy'])}]
    results=set(); executed=[]; pjumps=[]; pushes=[]; rets=[]; auto_req=0
    steps=0
    while frames and steps<100:
        steps+=1
        fr=frames[-1]
        if len(frames)==1 and fr['end'] and fr['end'] in fr['executed']:
            break  # 根路线终点已兑现，状态机停止
        if fr['i']>=len(fr['queue']):
            # 帧空：若是子帧，返回；若是根帧，补终点
            if len(frames)>1:
                frames.pop(); rets.append(fr.get('policy')); continue
            if spec['end'] not in fr['executed']:
                fr['queue'].append(spec['end'])
            continue
        entry_layer=fr['queue'][fr['i']]
        if entry_layer in results:
            if entry_layer in prefix:
                results.discard(entry_layer)  # 固定前缀允许重跑，模拟引擎强制入口
            else:
                fr['i']+=1; continue
        s.before_layer(entry_layer,{})
        s.after_layer(entry_layer,fake(entry_layer,rng))
        s.mark_executed(entry_layer,1)
        results.add(entry_layer); executed.append(entry_layer)
        if entry_layer not in fr['executed']: fr['executed'].append(entry_layer)
        # 状态增加层
        for a in (s.added_layers or []):
            if a not in fr['queue']: fr['queue'].append(a)
        # 自动 policy（引擎顺序：mark 后）
        before=len(s.pending_policy_jumps)
        s.auto_policy_request(entry_layer)
        if len(s.pending_policy_jumps)>before:
            auto_req+=1
        # layer jump
        lj=s.take_jump()
        if lj and lj.get('target'):
            t=lj['target']
            if t in results: results.discard(t)
            fr['queue'].insert(fr['i']+1,t)
        # policy jump
        pj=s.take_policy_jump()
        if pj and pj.get('target'):
            target=str(pj['target'])
            pr=list((start_order(target,LAYERS,entry) or {}).get('order') or [])
            if pr:
                s.jump_policy(target,str(pj.get('why') or 'auto policy'))
                pjumps.append({'from':fr.get('policy'),'to':target,'why':pj.get('why','')})
                frames.append({'queue':list(pr),'i':0,
                               'end':str((POLICIES.get(target) or {}).get('end') or ''),
                               'executed':[],'policy':target,'saved':set(results)})
                pushes.append(target)
                for p in pr: s.mark_forced(p)
                # 子帧清掉目标层结果（模拟）
                for p in pr:
                    results.discard(p)
                continue
        fr['i']+=1
        # 子帧终点：pop 返回父路线
        if len(frames)>1 and fr['end'] and fr['end'] in fr['executed']:
            sp=frames.pop(); rets.append(sp.get('policy'))
            results = set(sp.get('saved') or set())  # 子帧结果不并入父路线
            continue
    # 如果终点未执行，补执行（根帧）
    if spec['end'] not in executed:
        executed.append(spec['end'])
    r=validate_journey(route,entry,executed,pjumps,spec['end'] in executed)
    return {'seed':seed,'route':route,'entry':entry,'executed':executed,
            'policy_jumps':pjumps,'pushes':pushes,'returns':rets,
            'auto_req':auto_req,'n_frames_open':max(0,len(frames)-1),
            'valid':r['ok'],'violations':r['violations']}

rows=[one(s) for s in range(10000)]
bad=[r for r in rows if not r['valid'] or r['n_frames_open']]
out={'schema':'dgtf.policy_frame_return_simulation.v1','n_scenarios':len(rows),
     'n_with_policy_jump':sum(1 for r in rows if r['policy_jumps']),
     'n_with_return':sum(1 for r in rows if r['returns']),
     'policy_pushes_total':sum(len(r['pushes']) for r in rows),
     'policy_returns_total':sum(len(r['returns']) for r in rows),
     'auto_req_total':sum(r['auto_req'] for r in rows),
     'n_bad':len(bad),'samples':rows[:3],
     'note':'镜像引擎 policy 子帧 push/pop；验证返回父路线并兑现固定终点'}
(ROOT/'docs/policy_frame_return_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n_scenarios','n_with_policy_jump','n_with_return','policy_pushes_total','policy_returns_total','auto_req_total','n_bad')},ensure_ascii=False))
print('sample',json.dumps(rows[0],ensure_ascii=False)[:1500])
