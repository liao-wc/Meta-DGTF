# -*- coding: utf-8 -*-
"""最终质量/ready 验收包：机器门通过、残余错误和 human 保留项分开。"""
import json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
rep=json.loads((ROOT/'docs/multidomain_eval_latest.json').read_text(encoding='utf-8'))
sec=json.loads((ROOT/'docs/scenario_second_rubric_latest.json').read_text(encoding='utf-8'))
res=json.loads((ROOT/'docs/choice_residual_errors_latest.json').read_text(encoding='utf-8'))
prof=json.loads((ROOT/'docs/task_profile_accuracy_latest.json').read_text(encoding='utf-8'))
qdef=json.loads((ROOT/'docs/quality_definition_latest.json').read_text(encoding='utf-8'))
rows=rep.get('rows') or [];ch=[r for r in rows if r.get('kind')=='choice'];sc=[r for r in rows if r.get('kind')=='scenario']
out={'schema':'dgtf.final_quality_ready_acceptance_packet.v1','generated_at':datetime.now().astimezone().isoformat(timespec='seconds'),
 'machine_gate':{'choice_n':len(ch),'choice_quality_pass':sum(1 for r in ch if r.get('quality_pass')),
                 'choice_ready_pass':sum(1 for r in ch if r.get('ready_pass')),
                 'choice_correct':sum(1 for r in ch if r.get('correct')),
                 'choice_residual_n':len(res.get('items') or []),
                 'scenario_n':len(sc),'scenario_rubric_pass':sum(1 for r in sc if r.get('rubric_pass')),
                 'scenario_dual_rubric_consensus':sec.get('consensus_n')},
 'quality_semantics':{'answer_quality':list((qdef.get('answer_quality') or {}).keys()),
                      'human_authority':'human signoff remains separate; no AI signature',
                      'ready_note':'choice answer_ready=true；scenario machine ready=false 是原始证据语义，rubric consensus 是评估路径'},
 'residual':{'n':len(res.get('items') or []),'items':[{'id':x.get('id'),'domain':x.get('domain'),'complexity':x.get('complexity'),'status':'unresolved'} for x in (res.get('items') or [])]},
 'profile':{'domain_accuracy':prof.get('domain_accuracy'),'complexity_accuracy':prof.get('complexity_accuracy'),'status':'heuristic measured against benchmark metadata, not runtime human truth'},
 'human_actions':['opt: 抽检 12 个 rubric_consensus 场景','review 2 个 residual choice errors','human final quality/ready acceptance'],
 'note':'机器质量/ready 证据已齐；human 最终验收不由 AI 代签。'}
(ROOT/'docs/final_quality_ready_acceptance_packet_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out['machine_gate'],ensure_ascii=False))
