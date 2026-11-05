# -*- coding: utf-8 -*-
"""多任务场景仿真：不同问题类型 × 目标路线 × 观测分布。

目的：在零云条件下压测“状态机跳转 + 访问契约 + 路线终点”，
并产出阶段性验收报告所需统计。不调用 API。
"""
from __future__ import annotations
import json, random, sys, time
from pathlib import Path
ROOT = Path('.').resolve()
sys.path.insert(0, str(ROOT / 'dgtf_engine'))
from dgtf_v2.visit_contract import (  # noqa: E402
    LAYERS, make_visit_contract, route_answer_contract, decide_next,
)

ROUTES = {
    'descend': ['1', '0'],
    'ascend': ['0', '1'],
    'dialectic_descend': ['1', '0', '1', 'both', 'all'],
    'dialectic_ascend': ['0', '1', '0', 'both', 'all'],
}

# 任务类型 → 主要观测压力
OBS = {
    'factual': ['done', 'missing_evidence', 'no_unknown'],
    'philosophical': ['contradiction', 'unresolved_tension', 'done', 'cannot_integrate'],
    'engineering': ['missing_evidence', 'needs_structure', 'done', 'over_closure'],
    'predictive': ['missing_evidence', 'no_unknown', 'done'],
    'creative': ['no_tension', 'contradiction', 'done'],
    'policy': ['contradiction', 'over_closure', 'done', 'missing_answer'],
    'historical': ['missing_evidence', 'done', 'no_unknown'],
    'ethical': ['contradiction', 'unresolved_tension', 'done'],
    'mathematical': ['needs_structure', 'missing_evidence', 'done'],
    'risk': ['missing_answer', 'cannot_integrate', 'done'],
}

CASES = [
    ('cosmology', '宇宙为什么会从无生成有？', 'philosophical', 'dialectic_descend'),
    ('civilization', '文明演化的主要驱动力是什么？', 'historical', 'dialectic_ascend'),
    ('creativity', '创造的本质是什么？', 'philosophical', 'dialectic_descend'),
    ('determinism', '命运是否确定或可预测？', 'predictive', 'dialectic_ascend'),
    ('fact_check', '这份公开数据的统计口径是否可靠？', 'factual', 'ascend'),
    ('policy', '如何制定一项可执行的人工智能治理政策？', 'policy', 'dialectic_descend'),
    ('architecture', '如何设计一个可审计的分布式系统？', 'engineering', 'descend'),
    ('law', '这条合同条款在争议中应如何解释？', 'policy', 'descend'),
    ('medicine', '这种症状组合最可能的诊断路径是什么？', 'risk', 'ascend'),
    ('business', '新市场进入策略应如何取舍？', 'risk', 'descend'),
    ('education', '怎样设计一套能检验创造力的课程？', 'creative', 'dialectic_descend'),
    ('environment', '如何在增长与减排之间做长期权衡？', 'policy', 'dialectic_ascend'),
    ('security', '这条供应链的薄弱环节在哪里？', 'engineering', 'descend'),
    ('math', '这个命题需要哪些必要条件才能证明？', 'mathematical', 'ascend'),
    ('science', '这个实验结果支持还是否证原假设？', 'factual', 'ascend'),
    ('art', '一件作品为什么会被认为有创造性？', 'creative', 'dialectic_descend'),
    ('ethics', '自动驾驶的两难场景应如何裁决？', 'ethical', 'dialectic_ascend'),
    ('psychology', '如何区分真实改变与短期迎合？', 'philosophical', 'dialectic_descend'),
    ('economics', '通胀与就业的短期关系能否预测？', 'predictive', 'ascend'),
    ('language', '一个不可译词应如何在目标语言中保留？', 'creative', 'dialectic_ascend'),
    ('supply', '关键原材料的断供风险如何量化？', 'risk', 'descend'),
    ('energy', '能源转型的最优路径是什么？', 'policy', 'dialectic_descend'),
    ('public_health', '如何评估一项公共健康干预的净收益？', 'risk', 'ascend'),
    ('ai_governance', '模型能力评估应如何避免自我欺骗？', 'policy', 'dialectic_ascend'),
    ('archaeology', '没有文字证据时如何推断社会结构？', 'historical', 'ascend'),
    ('venture', '这个早期项目最该验证的假设是什么？', 'risk', 'ascend'),
    ('city', '城市更新如何兼顾效率与公平？', 'policy', 'dialectic_descend'),
    ('engineering_safety', '安全关键系统的失效边界如何证明？', 'engineering', 'descend'),
    ('scientific_revolution', '科学范式更替是连续还是断裂？', 'historical', 'dialectic_ascend'),
    ('personal_decision', '面对不确定选择，怎样保留退路？', 'philosophical', 'dialectic_descend'),
    ('mathematical_proof', '这个数学猜想需要哪些反例才能被推翻？', 'mathematical', 'ascend'),
    ('ai_alignment', '对齐问题的主要失败模式是什么？', 'philosophical', 'dialectic_descend'),
    ('climate_adaptation', '气候适应政策如何兼顾短期与长期？', 'policy', 'dialectic_ascend'),
    ('migration', '人口迁移的长期驱动因素如何识别？', 'historical', 'dialectic_descend'),
    ('language_change', '语言演变是渐变还是突变？', 'historical', 'dialectic_ascend'),
    ('institution', '制度变迁的路径依赖有多强？', 'historical', 'descend'),
    ('measurement', '这个指标是否在测量它声称的东西？', 'factual', 'descend'),
    ('causality', '相关性能否支持因果结论？', 'factual', 'ascend'),
    ('uncertainty', '在深不确定下怎样做可逆决策？', 'risk', 'descend'),
    ('scenario', '如何构造一个可证伪的未来情景？', 'predictive', 'ascend'),
    ('complexity', '复杂系统的涌现能否被预测？', 'predictive', 'dialectic_descend'),
    ('consciousness', '意识研究需要什么判别性实验？', 'philosophical', 'dialectic_ascend'),
    ('free_will', '自由意志与决定论能否共存？', 'philosophical', 'dialectic_descend'),
    ('origin_life', '生命起源的最小可检验条件是什么？', 'philosophical', 'ascend'),
    ('cosmic_fine_tuning', '精细调节论证的反例条件是什么？', 'philosophical', 'dialectic_ascend'),
    ('civilizational_collapse', '文明崩溃的早期信号有哪些？', 'historical', 'descend'),
    ('innovation', '创新扩散的瓶颈在供给还是需求？', 'policy', 'dialectic_descend'),
    ('inequality', '不平等如何影响长期增长？', 'policy', 'dialectic_ascend'),
    ('education_ai', 'AI 时代教育应保留什么不可替代性？', 'creative', 'dialectic_descend'),
    ('science_norm', '科学规范如何防止自我欺骗？', 'philosophical', 'descend'),
    ('peer_review', '同行评审的失效边界在哪里？', 'policy', 'descend'),
    ('open_data', '开放数据会促进还是阻碍创新？', 'policy', 'dialectic_ascend'),
    ('security_tradeoff', '安全与自由如何权衡？', 'ethical', 'dialectic_descend'),
    ('medical_uncertainty', '证据不足时如何做临床决策？', 'risk', 'ascend'),
    ('drug_trial', '这项试验的替代终点可靠吗？', 'factual', 'descend'),
    ('supply_chain', '供应链韧性应如何度量？', 'engineering', 'descend'),
    ('infrastructure', '基础设施的长期维护如何融资？', 'policy', 'dialectic_ascend'),
    ('space', '太空探索的优先级如何排序？', 'policy', 'descend'),
    ('art_ai', 'AI 生成艺术是否改变创造的定义？', 'creative', 'dialectic_descend'),
    ('cultural_heritage', '数字化能否保留文化遗产的原真性？', 'historical', 'dialectic_ascend'),
    ('quantum_measurement', '量子测量中的观察者角色如何检验？', 'philosophical', 'dialectic_descend'),
    ('thermodynamics', '熵增是否必然导向复杂结构？', 'philosophical', 'ascend'),
    ('evolution', '自然选择能否解释利他行为？', 'historical', 'descend'),
    ('brain', '意识与神经活动的关系如何检验？', 'philosophical', 'dialectic_ascend'),
    ('language_origin', '语言起源有哪些可检验假说？', 'historical', 'ascend'),
    ('math_foundation', '数学基础的公理选择如何裁决？', 'mathematical', 'descend'),
    ('statistics', '显著性检验是否被滥用？', 'factual', 'descend'),
    ('machine_learning', '模型泛化失败的边界在哪里？', 'engineering', 'descend'),
    ('robotics', '机器人安全边界如何认证？', 'engineering', 'descend'),
    ('cybersecurity', '零信任架构的失效条件是什么？', 'engineering', 'ascend'),
    ('privacy', '隐私与效用如何做可检验权衡？', 'ethical', 'dialectic_ascend'),
    ('copyright', 'AI 训练数据的版权边界如何划？', 'policy', 'dialectic_descend'),
    ('competition', '平台垄断的判定标准是什么？', 'policy', 'descend'),
    ('tax', '最优税制的经验证据是什么？', 'policy', 'ascend'),
    ('labor', '自动化对就业的净效应如何预测？', 'predictive', 'ascend'),
    ('urban', '城市密度与创新的因果方向是什么？', 'factual', 'descend'),
    ('agriculture', '农业转型的气候风险如何量化？', 'risk', 'ascend'),
    ('water', '水资源分配的公平标准如何确定？', 'ethical', 'dialectic_descend'),
    ('ocean', '海洋治理的公地悲剧如何避免？', 'policy', 'dialectic_ascend'),
    ('biodiversity', '生物多样性损失如何定价？', 'policy', 'descend'),
    ('pandemic', '下一次大流行的预警信号是什么？', 'predictive', 'ascend'),
    ('vaccine', '疫苗犹豫的因果机制如何识别？', 'factual', 'descend'),
    ('nutrition', '营养指南的证据等级如何评估？', 'risk', 'ascend'),
    ('mental_health', '心理干预的长期效果如何检验？', 'risk', 'dialectic_ascend'),
    ('addiction', '成瘾是选择还是疾病？', 'philosophical', 'dialectic_descend'),
    ('education_equity', '教育公平的可操作指标是什么？', 'policy', 'ascend'),
    ('assessment', '如何测量创造性而不奖励表演？', 'creative', 'dialectic_descend'),
    ('translation', '不可译性是否可被量化？', 'creative', 'ascend'),
    ('music', '音乐创新能否被历史数据解释？', 'historical', 'dialectic_ascend'),
    ('literature', '经典作品的价值由谁裁定？', 'ethical', 'dialectic_descend'),
    ('religion', '宗教演化可用哪些比较方法？', 'historical', 'ascend'),
    ('ritual', '仪式如何维持群体秩序？', 'historical', 'descend'),
    ('war', '战争爆发的早期预警是什么？', 'predictive', 'descend'),
    ('peace', '和平协议的可持续条件是什么？', 'policy', 'dialectic_ascend'),
    ('diplomacy', '外交信号的可信度如何评估？', 'policy', 'descend'),
    ('trade', '自由贸易的分配效应如何检验？', 'policy', 'ascend'),
    ('migration_policy', '移民融入的长期指标是什么？', 'policy', 'dialectic_descend'),
    ('demography', '低生育率能否被政策逆转？', 'predictive', 'ascend'),
    ('inequality_health', '健康不平等的因果路径是什么？', 'factual', 'descend'),
    ('measurement_bias', '指标偏差如何被系统性识别？', 'factual', 'ascend'),
    ('causal_discovery', '从观察数据能发现多少因果结构？', 'mathematical', 'ascend'),
    ('complexity_policy', '复杂政策如何做小规模试验？', 'policy', 'dialectic_ascend'),
    ('longtermism', '长期主义如何避免不可证伪？', 'philosophical', 'descend'),
    ('risk_communication', '风险沟通如何避免操纵？', 'ethical', 'dialectic_descend'),
    ('expertise', '专家判断何时可信？', 'philosophical', 'ascend'),
    ('science_policy', '科研资助如何评估长期价值？', 'policy', 'dialectic_ascend'),
]

def obs_for(rng, kind, step):
    pool = OBS.get(kind, OBS['factual'])
    if step == 0 and rng.random() < 0.25:
        return {'status': rng.choice(pool)}
    if rng.random() < 0.55:
        return {'status': 'done'}
    return {'status': rng.choice(pool)}

def simulate(case, seed):
    name, q, kind, route_name = case
    policy = 'dialectic' if route_name.startswith('dialectic') else route_name
    route = ROUTES[route_name]
    rng = random.Random(seed)
    idx = 0; layer = route[0]; visits = []; jump_count = 0; last_target = ''
    for step in range(80):
        c = make_visit_contract(q, policy, layer, why='任务小目标' if step else '',
                                subgoal=bool(step))
        obs = obs_for(rng, kind, step)
        dec = decide_next(c, obs, {'jump_count': jump_count, 'last_target': last_target,
                                   'max_jumps': 12})
        visits.append({'step': step, 'layer': layer, 'obs': obs,
                       'action': dec['action'], 'target': dec.get('target')})
        if dec['action'] in ('advance', 'complete'):
            idx += 1
            if idx >= len(route):
                ans = route_answer_contract(policy, q)
                return {'name': name, 'kind': kind, 'policy': policy,
                        'ok': True, 'visits': len(visits), 'final_layer': layer,
                        'route_end': route[-1], 'answer_contract': ans}
            layer = route[idx]; continue
        if dec['action'] == 'jump':
            t = dec.get('target')
            if t not in LAYERS:
                return {'name': name, 'ok': False, 'error': 'illegal_target:%r' % t,
                        'visits': len(visits)}
            jump_count += 1
            if jump_count > 12:
                return {'name': name, 'ok': False, 'error': 'jump_budget', 'visits': len(visits)}
            last_target = t; layer = t; continue
        if dec['action'] == 'stay':
            idx += 1
            if idx >= len(route):
                return {'name': name, 'ok': True, 'visits': len(visits),
                        'final_layer': layer, 'route_end': route[-1],
                        'answer_contract': route_answer_contract(policy, q)}
            layer = route[idx]; continue
        return {'name': name, 'ok': False, 'error': 'unknown_action:%r' % dec['action'],
                'visits': len(visits)}
    return {'name': name, 'ok': False, 'error': 'not_terminated', 'visits': len(visits)}

def main():
    t0 = time.time(); seeds = 300; rows = []
    for case in CASES:
        for seed in range(seeds):
            rows.append(simulate(case, seed))
    bad = [r for r in rows if not r.get('ok')]
    by_kind = {}
    for r in rows:
        by_kind.setdefault(r.get('kind'), [0, 0])
        by_kind[r['kind']][0] += 1
        if r.get('ok'):
            by_kind[r['kind']][1] += 1
    falsifier_ok = sum(1 for r in rows if (r.get('answer_contract') or {}).get('falsifier_required') is True)
    out = {
        'schema': 'dgtf.task_scenario_simulation.v1',
        'ts': time.strftime('%Y-%m-%d %H:%M:%S'),
        'ok': not bad,
        'n_tasks': len(CASES), 'seeds_per_task': seeds,
        'n_simulations': len(rows), 'failed': len(bad),
        'wall_s': round(time.time() - t0, 3),
        'kinds': {k: v[0] for k, v in by_kind.items()},
        'kind_pass': {k: v[1] for k, v in by_kind.items()},
        'routes': {k: len(v) for k, v in ROUTES.items()},
        'max_visits': max(r.get('visits', 0) for r in rows),
        'answer_contracts': sum(1 for r in rows if r.get('ok')),
        'falsifier_required_answers': falsifier_ok,
        'failures': [{'name': r['name'], 'error': r.get('error')} for r in bad[:10]],
    }
    (ROOT / 'docs/task_scenario_simulation_latest.json').write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(out, ensure_ascii=False))
    for r in bad[:5]: print('FAIL', r)
    return 0 if not bad else 1

if __name__ == '__main__':
    raise SystemExit(main())
