# -*- coding: utf-8 -*-
"""状态驱动中途跳层仿真：用真实 LayerScheduler，不调 LLM。

每个场景给随机 route 子集与随机运行信号；执行器按 after_layer/auto_request 的
状态请求插入下一层；验证：确实有跳转、没有死循环、终点可达、序列不是固定层序。
"""
import json, random
from pathlib import Path
import sys
ROOT = Path('.').resolve()
sys.path.insert(0, str(ROOT / 'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler

LAYERS = ['0', '1', 'both', 'all']
QUESTIONS = ['如何理解创造与秩序的关系？', '面对不确定选择，怎样保留退路？', '这个政策是否有效？']

def fake_view(entry, rng):
    if entry == '0':
        return {'candidates': [{'id': i} for i in range(rng.randint(0, 4))],
                'amps': [{'id': i} for i in range(rng.randint(0, 2))],
                'suspensions': [{'id': i} for i in range(rng.randint(0, 3))]}
    if entry == '1':
        return {'candidates': [{'id': i} for i in range(rng.randint(0, 4))],
                'provenance': [{'id': i} for i in range(rng.randint(0, 2))]}
    if entry == 'both':
        return {'threads': [{'id': i} for i in range(rng.randint(0, 3))],
                'adjudications': [{'id': i} for i in range(rng.randint(0, 2))]}
    return {'actions': [{'id': i} for i in range(rng.randint(0, 2))],
            'residual_risks': [{'id': i} for i in range(rng.randint(0, 2))]}

def run_one(seed):
    rng = random.Random(seed)
    policy = rng.choice(['descend', 'ascend', 'dialectic'])
    entry = rng.choice(['descend', 'ascend'])
    route = rng.sample(LAYERS, rng.randint(1, 3))
    # 至少有一个入口前缀层，便于观察前缀跳转
    if '0' not in route and '1' not in route:
        route.append('0')
    s = LayerScheduler(rng.choice(QUESTIONS), route, enforce=True,
                       entry_policy=policy, auto_jump=True,
                       dialectic_entry=entry, max_added=2, guard={})
    for x in route:
        s.mark_forced(x)
    queue = list(route)
    i = 0
    seq = []
    jumps = []
    skipped = 0
    while i < len(queue) and i < 24:
        lay = str(queue[i])
        dec = s.before_layer(lay, {})
        if dec.get('action') == 'skip':
            skipped += 1
            i += 1
            continue
        v = fake_view(lay, rng)
        s.after_layer(lay, v)
        s.mark_executed(lay, 1)
        seq.append(lay)
        # 状态增加层
        for a in (s.added_layers or []):
            if a not in queue:
                queue.append(a)
        # 状态请求跳层
        lj = s.take_jump()
        if not lj and s.auto_jump_enabled:
            s.auto_request(lay)
            lj = s.take_jump()
        if lj:
            target = str(lj.get('target') or '')
            if target in LAYERS:
                jumps.append({'from': lay, 'to': target, 'why': lj.get('why', '')})
                queue.insert(i + 1, target)
        i += 1
    goal = dict(s.goal or {})
    end = str(goal.get('end') or '')
    reached = bool(end and end in set(seq))
    return {'seed': seed, 'policy': policy, 'entry': entry,
            'initial_route': route, 'executed': seq, 'jumps': jumps,
            'skipped': skipped, 'reached_end': reached,
            'start_completed': bool(goal.get('start_completed')),
            'jump_count': int(s.jump_count), 'terminated': i < 24}

def main():
    rows = [run_one(s) for s in range(2000)]
    bad = [r for r in rows if not r['terminated'] or any(
        j['to'] not in LAYERS for j in r['jumps'])]
    changed = [r for r in rows if r['jumps']]
    reach = [r for r in rows if r['reached_end']]
    out = {'schema': 'dgtf.state_driven_jump_simulation.v1',
           'n_scenarios': len(rows), 'n_with_jumps': len(changed),
           'n_reached_end': len(reach), 'n_bad': len(bad),
           'max_executed': max(len(r['executed']) for r in rows),
           'samples': rows[:5],
           'note': '真实 LayerScheduler + 合成 view；不调 LLM；验证状态信号可改变执行序列'}
    (ROOT / 'docs/state_driven_jump_simulation_latest.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({k: out[k] for k in ('n_scenarios','n_with_jumps','n_reached_end','n_bad','max_executed')}, ensure_ascii=False))
    print('sample', json.dumps(rows[0], ensure_ascii=False)[:1200])

if __name__ == '__main__':
    main()
