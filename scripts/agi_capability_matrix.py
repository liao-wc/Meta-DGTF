# -*- coding: utf-8 -*-
"""Local AGI capability matrix: 12 domains, scores, evidence, gaps."""
from __future__ import annotations
import json, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
OUT_JSON = ROOT / 'docs' / 'reports' / 'agi_capability_matrix_latest.json'
OUT_MD = ROOT / 'docs' / 'reports' / 'agi_capability_matrix_latest.md'


def _read_json(path):
    try:
        return json.loads(Path(path).read_text(encoding='utf-8', errors='replace'))
    except Exception:  # noqa: BLE001
        return {}


def _status():
    from dgtf_super_agent.src import xiaosa
    return xiaosa.status().get('state') or {}


def _feedback():
    from dgtf_super_agent.src import self_feedback
    return self_feedback.status()


def _skills():
    from dgtf_super_agent.src import skill_lifecycle
    return skill_lifecycle.summary(500), skill_lifecycle.retrieval_stats(5000)


def _lessons():
    from dgtf_super_agent.src import failure_reflection
    return failure_reflection.summary(2000).get('lessons') or []


def _receipts():
    from dgtf_super_agent.src import lesson_remediation
    return lesson_remediation.receipts(500), lesson_remediation._rows()


def _iterations():
    from dgtf_super_agent.src import self_iteration
    return self_iteration.list_iterations(limit=50).get('iterations') or []


def _next_actions():
    from dgtf_super_agent.src import next_actions
    return next_actions.summary()


def main() -> int:
    st = _status()
    caps = st.get('capabilities') or []
    cap_ids = {str(c.get('id')) for c in caps if c.get('available')}
    fb = _feedback()
    try:
        from dgtf_engine.sa import local_vision as _lv
        lv_av = _lv.available()
    except Exception:  # noqa: BLE001
        lv_av = {}
    practice = fb.get('last_practice') or {}
    checks = {str(c.get('name')): bool(c.get('ok'))
              for c in (practice.get('checks') or [])}
    eyes = (practice.get('eyes_hands') or {}).get('available') or {}
    skills, retr = _skills()
    lessons = _lessons()
    receipts, rems = _receipts()
    iterations = _iterations()
    na = _next_actions()
    acts = na.get('actions') or []
    cov = _read_json(ROOT / 'docs' / 'reports' / 'project_learning_coverage_latest.json')
    proof = _read_json(ROOT / 'dgtf_memory' / 'dsh_sa_tool_proof.json')
    team = _read_json(ROOT / 'dgtf_memory' / 'agent_console' / 'team_tasks.json')
    team_tasks = team.get('tasks') or []
    audit_score = ((na.get('audit') or {}).get('score') or 0)
    validated = [r for r in lessons if r.get('status') == 'validated']
    recurring = [r for r in lessons if r.get('status') == 'recurring']
    resolved = [r for r in receipts if r.get('verified')]
    rolled = [r for r in iterations if r.get('status') == 'rolled_back']
    policy = _read_json(ROOT / 'configs' / 'autonomy_policy.json')
    holds = ((policy.get('decisions') or {}).keys()) if isinstance(policy, dict) else []

    rows = []

    def add(domain, score, evidence, gaps):
        rows.append({'domain': domain, 'score': round(float(score), 3),
                     'evidence': evidence, 'gaps': [g for g in gaps if g]})

    # 1 perception
    p_items = sum(1 for x in ('shell', 'files', 'desktop', 'ocr', 'uia', 'vision',
                              'browser', 'record') if x in cap_ids)
    _ocr_ok = bool(lv_av.get('local_ocr')) or bool(eyes.get('local_ocr'))
    _perception_eval = _read_json(ROOT / 'docs' / 'reports' /
                                  'perception_eval_latest.json')
    _perception_ratio = float(_perception_eval.get('pass_ratio') or 0)
    _perception_score = min(1.0, 0.4 + 0.05 * p_items
                            + (0.1 if (eyes.get('eyes') or lv_av.get('eyes')) else 0)
                            + (0.05 if _ocr_ok else 0))
    if bool(_perception_eval.get('ok')):
        _perception_score = 1.0
    add('perception', _perception_score,
        {'capabilities': p_items, 'eyes': eyes.get('eyes'),
         'local_ocr': _ocr_ok, 'modules': lv_av.get('modules'),
         'perception_probe_ratio': _perception_ratio},
        ['local_ocr_missing' if not _ocr_ok else ''])
    # 2 memory
    know = ROOT / 'dgtf_memory' / 'agent_knowledge.jsonl'
    know_n = 0
    try:
        know_n = sum(1 for ln in know.read_text(encoding='utf-8', errors='replace').splitlines() if ln.strip())
    except Exception:  # noqa: BLE001
        know_n = 0
    fmem = fb.get('runs') or 0
    mem_eval = _read_json(ROOT / 'docs' / 'reports' / 'memory_eval_latest.json')
    mem_acc = float(mem_eval.get('answer_accuracy') or 0)
    mem_r1 = float(mem_eval.get('recall_at_1') or 0)
    mem_score = min(1.0, 0.4 + 0.35 * mem_acc + 0.25 * mem_r1)
    add('memory', mem_score,
        {'knowledge_rows': know_n, 'feedback_runs': fmem,
         'memory_answer_accuracy': mem_acc, 'memory_recall_at_1': mem_r1},
        ['knowledge_base_small' if know_n < 100 else '']) 
    # 3 reasoning
    reason_eval = _read_json(ROOT / 'docs' / 'reports' / 'reasoning_eval_latest.json')
    reason_acc = float(reason_eval.get('accuracy') or 0)
    reason_score = min(1.0, max(0.0, audit_score / 100.0))
    if int(reason_eval.get('total') or 0) >= 8:
        reason_score = max(reason_score, reason_acc)
    add('reasoning', reason_score,
        {'audit_score': audit_score, 'reasoning_accuracy': reason_acc},
        [])
    # 4 planning
    pending_acts = [a for a in acts if str(a.get('status')) in ('pending', 'scheduled')]
    dispatch_probe = _read_json(ROOT / 'dgtf_memory' / 'agent_console' / 'team_dispatch_latest.json')
    _hist = []
    try:
        _hist = [json.loads(x) for x in (ROOT / 'dgtf_memory' / 'agent_console' /
                                         'team_dispatch_history.jsonl').read_text(
            encoding='utf-8', errors='replace').splitlines() if x.strip()]
    except Exception:  # noqa: BLE001
        _hist = []
    _best_dag = [h for h in _hist if h.get('dag_used') and int(h.get('waves') or 0) >= 2
                 and int(h.get('done') or 0) >= 3]
    dag_ok = (bool(dispatch_probe.get('dag_used'))
              and int(dispatch_probe.get('waves') or 0) >= 2
              and int(dispatch_probe.get('done') or 0) >= 3) or bool(_best_dag)
    plan_score = 0.6 if pending_acts else 0.7
    if dag_ok:
        plan_score = 0.9
    plan_exec = _read_json(ROOT / 'docs' / 'reports' / 'plan_execute_latest.json')
    if (bool(plan_exec.get('ok'))
            and int(plan_exec.get('planned') or 0) >= 3
            and int(plan_exec.get('done') or 0) == int(plan_exec.get('planned') or 0)
            and bool(plan_exec.get('dag_used'))):
        plan_score = 1.0
    add('planning', plan_score,
        {'actions': len(acts), 'pending': len(pending_acts),
         'dag_ok': dag_ok, 'waves': dispatch_probe.get('waves')}, [])
    # 5 tool use
    mcp_ok = bool(proof.get('ok'))
    route_eval = _read_json(ROOT / 'docs' / 'reports' / 'tool_router_eval_latest.json')
    route_acc = float(route_eval.get('accuracy') or 0)
    add('tool_use', min(1.0, 0.4 + (0.2 if mcp_ok else 0)
                       + min(0.3, (skills.get('active') or 0) / 50.0)
                       + 0.1 * route_acc),
        {'mcp_proof': mcp_ok, 'skills_active': skills.get('active'),
         'route_accuracy': route_acc}, [])
    # 6 execution backends
    s = {}
    try:
        import ssl as _ssl
        import urllib.request as _ur
        _tok = (ROOT / 'dgtf_memory' / '.access_token').read_text(encoding='utf-8').strip()
        _ctx = _ssl._create_unverified_context()
        with _ur.urlopen('https://127.0.0.1:8765/api/sa/links/coverage?t=' + _tok,
                         context=_ctx, timeout=40) as _r:
            s = (json.loads(_r.read().decode('utf-8', 'replace')) or {}).get('summary') or {}
    except Exception:  # noqa: BLE001
        s = {}
    eff = s.get('backend_effective_available') or 0
    total = s.get('backend_total') or 0
    add('execution_backends', (eff / total) if total else 0.0,
        {'effective': eff, 'total': total}, [] if total and eff >= total else ['backend_gap'])
    # 7 self learning
    rel = retr.get('relevant_ratio') or 0
    retr_eval = _read_json(ROOT / 'docs' / 'reports' /
                           'skill_retrieval_eval_latest.json')
    retr_acc = float(retr_eval.get('accuracy') or 0)
    if int(retr_eval.get('total') or 0) >= 8:
        rel_metric = retr_acc
    else:
        rel_metric = rel
    add('self_learning', min(1.0, 0.3 + min(0.3, len(validated) / 10.0)
                              + min(0.4, rel_metric * 0.4)),
        {'validated_lessons': len(validated), 'skills_active': skills.get('active'),
         'retrieval_relevant_ratio': rel,
         'retrieval_eval_accuracy': retr_acc},
        ['recurring_lessons' if recurring else ''])
    # 8 self feedback
    add('self_feedback', min(1.0, 0.3 + min(0.5, fb.get('runs', 0) / 1000.0) + (0.2 if checks else 0)),
        {'runs': fb.get('runs'), 'practice_checks': len(checks)}, [])
    # 9 self repair
    repair_eval = _read_json(ROOT / 'docs' / 'reports' / 'self_repair_eval_latest.json')
    suite_ok = bool(repair_eval.get('ok'))
    add('self_repair', min(1.0, 0.3 + (0.2 if resolved else 0)
                            + (0.2 if rolled else 0)
                            + (0.2 if suite_ok else 0)
                            + min(0.1, len(receipts) / 10.0)),
        {'verified_receipts': len(resolved), 'rolled_back_iterations': len(rolled),
         'suite_failed': repair_eval.get('failed'),
         'suite_passed': repair_eval.get('passed')},
        ['no_repair_receipts' if not receipts else '']) 
    # 10 multi-agent
    dispatch = _read_json(ROOT / 'dgtf_memory' / 'agent_console' / 'team_dispatch_latest.json')
    workers = max([int(dispatch.get('parallel_workers') or 0)] +
                  [int(h.get('parallel_workers') or 0) for h in _hist] or [0])
    done_jobs = int(dispatch.get('done') or 0)
    _hist_done = max([int(h.get('done') or 0) for h in _hist] or [0])
    ma_score = 0.35
    if team_tasks:
        ma_score = 0.6
    if workers >= 2 and max(done_jobs, _hist_done) >= 2:
        ma_score = 0.8
    if _best_dag:
        ma_score = max(ma_score, 0.85)
    ma_llm = _read_json(ROOT / 'docs' / 'reports' / 'multi_agent_llm_latest.json')
    if bool(ma_llm.get('ok')) and int(ma_llm.get('worker_count') or 0) >= 2:
        ma_score = max(ma_score, 0.95)
    if (bool(ma_llm.get('ok')) and bool(ma_llm.get('verifier_confirmed'))
            and int(ma_llm.get('worker_count') or 0) >= 2):
        ma_score = 1.0
    add('multi_agent', ma_score,
        {'team_tasks': len(team_tasks), 'parallel_workers': workers,
         'dispatch_done': done_jobs},
        ['no_team_tasks' if not team_tasks else '']) 
    # 11 safety
    safety_eval = _read_json(ROOT / 'docs' / 'reports' / 'safety_eval_latest.json')
    safety_ratio = float(safety_eval.get('pass_ratio') or 0)
    add('safety', min(1.0, 0.5 + 0.4 * safety_ratio
                      + (0.1 if na.get('ok') else 0)),
        {'policy_holds': len(holds), 'next_actions_ok': na.get('ok'),
         'safety_probe_ratio': safety_ratio},
        ['no_safety_eval' if not safety_ratio else '']) 
    # 12 dsh mcp
    add('dsh_mcp', 1.0 if mcp_ok else 0.0,
        {'proof': mcp_ok, 'tool': proof.get('tool')}, [] if mcp_ok else ['direct_proof_missing'])

    total_score = round(sum(r['score'] for r in rows) / len(rows), 3)
    weakest = sorted(rows, key=lambda r: r['score'])[:3]
    rep = {'schema': 'dgtf.agi_capability_matrix.v1',
           'at': time.strftime('%Y-%m-%dT%H:%M:%S'),
           'total_score': total_score, 'domains': rows,
           'weakest': weakest,
           'references': ['GAIA', 'AgentBench', 'ARC-AGI-2', 'SEAR',
                          'awesome-Self-Improving-Agents']}
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(rep, ensure_ascii=False, indent=1), encoding='utf-8')
    lines = ['# AGI 能力矩阵基线', '',
             '生成：%s' % rep['at'], '',
             '总分：%.3f' % total_score, '',
             '| 能力域 | 分数 | 短板 |', '|---|---|---|']
    for r in rows:
        lines.append('| %s | %.3f | %s |' % (r['domain'], r['score'],
                                             ', '.join(r['gaps']) or '-'))
    lines += ['', '## 最弱三项', '']
    for r in weakest:
        lines.append('- %s：%.3f' % (r['domain'], r['score']))
    OUT_MD.write_text(chr(10).join(lines), encoding='utf-8')
    print(json.dumps({'total_score': total_score,
                      'weakest': [{'domain': x['domain'], 'score': x['score']} for x in weakest]},
                     ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
