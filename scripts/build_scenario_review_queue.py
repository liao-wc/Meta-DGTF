# -*- coding: utf-8 -*-
"""开放场景 rubric 通过后进入 human/rubric 复核队列（不改 machine ready）。"""
from __future__ import annotations
import json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
REP=ROOT/'docs'/'multidomain_eval_latest.json'
OUT=ROOT/'docs'/'scenario_human_review_queue_latest.json'
def build()->dict:
    rep=json.loads(REP.read_text(encoding='utf-8'))
    rows=[r for r in rep.get('rows') or [] if r.get('kind')=='scenario']
    try:
        second={x['id']:x for x in (json.loads((ROOT/'docs/scenario_second_rubric_latest.json').read_text(encoding='utf-8')).get('items') or [])}
    except Exception:  # noqa: BLE001
        second={}
    items=[]
    for r in rows:
        items.append({'id':r.get('id'),'domain':r.get('domain'),'complexity':r.get('complexity'),
                      'rubric_score':r.get('rubric_score'),'rubric_quality':r.get('rubric_quality'),
                      'rubric_ready':r.get('rubric_ready'),
                      'machine_quality':r.get('quality'),'machine_ready':r.get('ready'),
                      'status':('rubric_consensus' if (second.get(r.get('id')) or {}).get('consensus_rubric_verified')
                                else 'pending_human_or_rubric_final'),
                      'required':('第二 rubric 已通过；human 抽检可选'
                                  if (second.get(r.get('id')) or {}).get('consensus_rubric_verified')
                                  else '人类抽检或第二 rubric 评审'),
                      'second_rubric_score':(second.get(r.get('id')) or {}).get('second_rubric_score'),
                      'answer_excerpt':str(r.get('answer') or '')[:1200]})
    out={'schema':'dgtf.scenario_human_review_queue.v1','generated_at':datetime.now().isoformat(timespec='seconds'),
         'n':len(items),'items':items,
         'policy':'rubric_verified 只进入复核队列，不直接写 machine verified / production ready。',
         'note':'复杂/开放题必须 human 或第二 rubric 评审后才能作为最终验收。'}
    OUT.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    return out
if __name__=='__main__':
    o=build();print(json.dumps({'n':o['n'],'path':str(OUT)},ensure_ascii=False))
