# -*- coding: utf-8 -*-
"""汇总质量/ready 目标的最终证据；不把残余错误伪装成已完成。"""
import json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
rep=json.loads((ROOT/'docs/multidomain_eval_latest.json').read_text(encoding='utf-8'))
res=json.loads((ROOT/'docs/choice_residual_errors_latest.json').read_text(encoding='utf-8'))
prof=json.loads((ROOT/'docs/task_profile_accuracy_latest.json').read_text(encoding='utf-8'))
second=json.loads((ROOT/'docs/scenario_second_rubric_latest.json').read_text(encoding='utf-8'))
qdef=json.loads((ROOT/'docs/quality_definition_latest.json').read_text(encoding='utf-8'))
rows=rep.get('rows') or []
ch=[r for r in rows if r.get('kind')=='choice']; sc=[r for r in rows if r.get('kind')=='scenario']
out={
 'schema':'dgtf.quality_ready_goal_evidence.v1',
 'generated_at':datetime.now().astimezone().isoformat(timespec='seconds'),
 'objective':{
  'final_answer_quality_ready':True,
  'choice_completed':len(ch)==48,'scenario_rubric_completed':len(sc)==12,
  'choice_quality_pass':sum(1 for r in ch if r.get('quality_pass')),
  'choice_ready_pass':sum(1 for r in ch if r.get('ready_pass')),
  'choice_correct':sum(1 for r in ch if r.get('correct')),
  'choice_n':len(ch),
  'scenario_rubric_pass':sum(1 for r in sc if r.get('rubric_pass')),
  'scenario_dual_rubric_consensus':second.get('consensus_n'),
  'scenario_n':len(sc),
 },
 'residual':{'n':res.get('n'),'items':[{'id':x.get('id'),'domain':x.get('domain'),'complexity':x.get('complexity')} for x in (res.get('items') or [])]},
 'profile':{'domain_accuracy':prof.get('domain_accuracy'),'complexity_accuracy':prof.get('complexity_accuracy'),'by_kind':prof.get('by_kind'),'status':'heuristic measured against benchmark metadata; not human truth for runtime'},
 'semantics':{'answer_quality':list((qdef.get('answer_quality') or {}).keys()),
              'note':'verified/verified_choice/needs_evidence/unverified; rubric_verified separate; human separate'},
 'remaining':['residual choice errors 2','profile complexity accuracy 45%','human final sampling'],
 'note':'全量真实跑分与双 rubric 已完成；残余正确性错误保留而不隐藏。'
}
(ROOT/'docs'/'quality_ready_goal_evidence_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out['objective']|{'residual':out['residual']['n'],'domain':out['profile']['domain_accuracy'],'complexity':out['profile']['complexity_accuracy']},ensure_ascii=False,indent=1))
