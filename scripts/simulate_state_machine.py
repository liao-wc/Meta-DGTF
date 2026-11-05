# -*- coding: utf-8 -*-
"""状态机/访问契约仿真：大批量观测 → 跳转 → 路线终点。

不调用引擎、不调用 API。用于在零云环境下压测跳转规则是否终止、
是否到达 route_end、是否产生非法跳转/无限循环。
"""
from __future__ import annotations
import json, random, sys, time
from pathlib import Path

ROOT = Path('.').resolve()
sys.path.insert(0, str(ROOT / 'dgtf_engine'))
from dgtf_v2.visit_contract import (  # noqa: E402
    LAYERS, POLICIES, make_visit_contract, route_answer_contract, decide_next,
)

Q = '如何理解创造与秩序的关系？'

ROUTES = {
    'descend': ['1', '0'],
    'ascend': ['0', '1'],
    'dialectic_descend': ['1', '0', '1', 'both', 'all'],
    'dialectic_ascend': ['0', '1', '0', 'both', 'all'],
}

STATUS_POOL = [
    'done', 'missing_evidence', 'contradiction', 'no_tension',
    'no_unknown', 'missing_answer', 'cannot_integrate',
    'over_closure', 'needs_structure', 'unresolved_tension',
]

def _obs(rng, layer, step):
    # 保证多数访问最终 done，便于观察终点；其余按矩阵触发跳转。
    if step == 0 and rng.random() < 0.35:
        return {'status': rng.choice(STATUS_POOL)}
    if rng.random() < 0.55:
        return {'status': 'done'}
    return {'status': rng.choice(STATUS_POOL)}

def simulate(name, seed: int):
    policy = 'dialectic' if name.startswith('dialectic') else name
    entry = 'ascend' if name.endswith('ascend') else ('descend' if name.startswith('dialectic') else '')
    route = ROUTES[name]
    rng = random.Random(seed)
    idx = 0
    layer = route[0]
    visits = []
    stay_count = 0
    for step in range(60):
        sub = bool(stay_count or (step and rng.random() < 0.2))
        c = make_visit_contract(Q, policy, layer, why='仿真小目标' if sub else '',
                                subgoal=sub)
        obs = _obs(rng, layer, step)
        dec = decide_next(c, obs)
        visits.append({'step': step, 'layer': layer, 'obs': obs,
                       'action': dec['action'], 'target': dec.get('target'),
                       'max_rounds': c['max_rounds']})
        if dec['action'] in ('advance', 'complete'):
            stay_count = 0
            idx += 1
            if idx >= len(route):
                return {'name': name, 'seed': seed, 'ok': True, 'visits': visits,
                        'final_layer': layer, 'route_end': route[-1],
                        'answer_contract': route_answer_contract(policy, Q)}
            layer = route[idx]
            continue
        if dec['action'] == 'stay':
            stay_count += 1
            if stay_count >= int(c['max_rounds']):
                # 到达本次访问上限，强制沿路线前进，防止无限 stay。
                stay_count = 0
                idx += 1
                if idx >= len(route):
                    return {'name': name, 'seed': seed, 'ok': True, 'visits': visits,
                            'final_layer': layer, 'route_end': route[-1],
                            'answer_contract': route_answer_contract(policy, Q)}
                layer = route[idx]
            continue
        if dec['action'] == 'jump':
            target = dec.get('target')
            if target not in LAYERS:
                return {'name': name, 'seed': seed, 'ok': False,
                        'error': '非法跳转目标 %r' % target, 'visits': visits}
            layer = target
            continue
        return {'name': name, 'seed': seed, 'ok': False,
                'error': '未知动作 %r' % dec['action'], 'visits': visits}
    return {'name': name, 'seed': seed, 'ok': False,
            'error': '60 次访问内未终止', 'visits': visits}

def main():
    t0 = time.time()
    rows = []
    # 4 条默认路线 × 5000 seeds = 20000 条仿真；纯函数，秒级。
    seeds = 5000
    for name in ROUTES:
        for seed in range(seeds):
            rows.append(simulate(name, seed))
    bad = [r for r in rows if not r.get('ok')]
    # 契约矩阵也做全量静态检查
    contracts = []
    for p in POLICIES:
        for l in LAYERS:
            c = make_visit_contract(Q, p, l, why='仿真小目标', subgoal=True)
            assert c['max_rounds'] == 3
            assert c['route_end'] in ('0', '1', 'all')
            contracts.append({'policy': p, 'layer': l, 'needs': c['needs'],
                              'done_when': c['done_when'], 'max_rounds': c['max_rounds']})
    out = {
        'schema': 'dgtf.state_machine_simulation.v1',
        'ts': time.strftime('%Y-%m-%d %H:%M:%S'),
        'ok': not bad,
        'n': len(rows), 'failed': len(bad),
        'contracts': len(contracts),
        'wall_s': round(time.time() - t0, 3),
        'routes': {k: len(v) for k, v in ROUTES.items()},
        'failures': [{'name': r['name'], 'seed': r['seed'], 'error': r.get('error')} for r in bad[:10]],
        'max_visits': max(len(r.get('visits') or []) for r in rows),
    }
    (ROOT / 'docs/state_machine_simulation_latest.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False))
    for r in bad[:5]:
        print('FAIL', r['name'], r['seed'], r.get('error'))
        for v in (r.get('visits') or [])[-8:]:
            print(' ', v)
    return 0 if not bad else 1

if __name__ == '__main__':
    raise SystemExit(main())
