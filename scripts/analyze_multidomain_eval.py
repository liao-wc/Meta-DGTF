# -*- coding: utf-8 -*-
"""从多领域评估结果分析质量短板与下一步改进。"""
from __future__ import annotations
import json
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
REPORT=ROOT/'docs'/'multidomain_eval_latest.json'
OUT=ROOT/'docs'/'multidomain_eval_analysis_latest.json'

def build()->dict:
    d=json.loads(REPORT.read_text(encoding='utf-8'))
    rows=d.get('rows') or []
    ch=[r for r in rows if r.get('kind')=='choice']
    sc=[r for r in rows if r.get('kind')=='scenario']
    fail=Counter()
    for r in rows:
        if r.get('kind')=='choice':
            if not r.get('ok'): fail['run_failed']+=1
            if not r.get('correct'): fail['choice_wrong_or_unparsed']+=1
            if r.get('quality') not in ('verified','verified_choice'): fail['choice_quality_not_verified']+=1
            if not r.get('ready'): fail['choice_not_ready']+=1
            if (r.get('route_coverage') or 0)<1.0: fail['choice_contract_incomplete']+=1
        else:
            if not r.get('ok'): fail['run_failed']+=1
            if not r.get('rubric_pass'): fail['scenario_rubric_not_pass']+=1
            if r.get('rubric_quality')!='rubric_verified': fail['scenario_rubric_quality_fail']+=1
            if not r.get('ready'): fail['scenario_machine_not_ready']+=1
    rec=[]
    if any(r.get('quality')=='verified_choice' for r in ch):
        rec.append("选择题 verified_choice 路径已出现；继续验证选项准确性与 ready 一致性")
    if any(not r.get('ready') for r in ch):
        rec.append("选择题仍有机器 ready=false：检查四层过程标准/预算/契约门")
    if any(r.get('predicted') in (None,'') for r in ch):
        rec.append("选择题存在解析不到选项：改进 final answer directness/choice extraction")
    if any(r.get('profile_domain_hit') is False for r in rows):
        rec.append("领域画像与基准人工元数据不一致：继续修正领域关键词/权重")
    if any(r.get('profile_complexity_hit') is False for r in rows):
        rec.append("复杂度画像与基准人工元数据不一致：检查长度/多约束启发式")
    if sc:
        rec.append("开放场景以 rubric_verified 作为评估质量；机器 answer_ready 仍 false 是原始语义，不应混用")
    if any(r.get('rubric_score',0)>=1.5 for r in sc):
        rec.append("rubric 通过场景可进入 human 抽检，而非直接标 production verified")
    try:
        _pa=json.loads((ROOT/'docs/task_profile_accuracy_latest.json').read_text(encoding='utf-8'))
    except Exception:  # noqa: BLE001
        _pa={}
    try:
        _q=json.loads((ROOT/'docs/scenario_human_review_queue_latest.json').read_text(encoding='utf-8'))
    except Exception:  # noqa: BLE001
        _q={}
    try:
        _sr=json.loads((ROOT/'docs/scenario_second_rubric_latest.json').read_text(encoding='utf-8'))
    except Exception:  # noqa: BLE001
        _sr={}
    out={'schema':'dgtf.multidomain_eval_analysis.v1','generated_at':datetime.now().isoformat(timespec='seconds'),
         'n':len(rows),'choice_n':len(ch),'scenario_n':len(sc),
         'choice_correct_rate': round(sum(1 for r in ch if r.get('correct'))/max(1,len(ch)),3),
         'choice_quality_pass_rate': round(sum(1 for r in ch if r.get('quality_pass'))/max(1,len(ch)),3),
         'choice_ready_pass_rate': round(sum(1 for r in ch if r.get('ready_pass'))/max(1,len(ch)),3),
         'choice_strict_pass_rate': round(sum(1 for r in ch if r.get('strict_pass'))/max(1,len(ch)),3),
         'choice_eval_pass_rate': round(sum(1 for r in ch if r.get('evaluation_pass'))/max(1,len(ch)),3),
         'scenario_rubric_pass_rate': round(sum(1 for r in sc if r.get('rubric_pass'))/max(1,len(sc)),3),
         'scenario_rubric_quality_rate': round(sum(1 for r in sc if r.get('rubric_quality')=='rubric_verified')/max(1,len(sc)),3),
         'scenario_eval_pass_rate': round(sum(1 for r in sc if r.get('evaluation_pass'))/max(1,len(sc)),3),
         'profile_domain_accuracy': round(sum(1 for r in rows if r.get('profile_domain_hit'))/max(1,len(rows)),3),
         'profile_complexity_accuracy': round(sum(1 for r in rows if r.get('profile_complexity_hit'))/max(1,len(rows)),3),
         'task_profile_accuracy':{'n':_pa.get('n'),'domain_accuracy':_pa.get('domain_accuracy'),
                                   'complexity_accuracy':_pa.get('complexity_accuracy'),
                                   'by_kind':_pa.get('by_kind')},
         'scenario_human_review_queue':{'n':_q.get('n'),'policy':_q.get('policy')},
         'scenario_second_rubric':{'n':_sr.get('n'),'consensus_n':_sr.get('consensus_n'),
                                   'human_review_n':_sr.get('human_review_n')},
         'failure_modes':dict(fail),'recommendations':rec,
         'quality_semantics':{'machine_answer_quality':'verified | verified_choice | needs_evidence | unverified',
                              'scenario_rubric_quality':'rubric_verified | rubric_partial | rubric_unverified',
                              'production_ready':'answer_ready (machine)',
                              'evaluation_ready':'choice evaluation_pass / scenario rubric_ready'},
         'note':'不把 rubric_verified 混成 machine verified；不把 machine ready=false 解释为答案为空。'}
    OUT.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    return out

if __name__=='__main__':
    o=build();print(json.dumps(o,ensure_ascii=False,indent=2))
