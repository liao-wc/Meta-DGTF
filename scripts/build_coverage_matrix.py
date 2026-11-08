# -*- coding: utf-8 -*-
"""多领域多场景覆盖矩阵：选择题 + 开放场景。"""
from __future__ import annotations
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
md=json.loads((ROOT/'docs/multidomain_benchmark_latest.json').read_text(encoding='utf-8'))
sc=json.loads((ROOT/'docs/scenario_suite_report_latest.json').read_text(encoding='utf-8')) if (ROOT/'docs/scenario_suite_report_latest.json').is_file() else {}
# scenario report path is docs/scenario_suite_latest.json
sc=json.loads((ROOT/'docs/scenario_suite_latest.json').read_text(encoding='utf-8'))
case=json.loads((ROOT/'benchmarks/scenarios_v1/cases.json').read_text(encoding='utf-8'))
dom=Counter()
cplx=Counter()
scen=Counter()
for k,v in (md.get('domains') or {}).items(): dom[k]+=int(v)
for k,v in (md.get('complexity') or {}).items(): cplx[k]+=int(v)
for c in case.get('cases') or []:
    dom[c.get('domain') or 'general']+=1
    cplx[c.get('complexity') or 'unknown']+=1
    scen[c.get('scenario') or 'unknown']+=1
TARGET=["math","natural_science","medicine_health","engineering_tech","computing_ai",
        "law_policy","economics_finance","history_archaeology","geography_climate",
        "philosophy_ethics","social_psychology","business_management",
        "language_literature","arts_culture","daily_life","education"]
missing=[d for d in TARGET if dom.get(d,0)==0]
out={"schema":"dgtf.coverage_matrix.v1","generated_at":datetime.now().isoformat(timespec='seconds'),
     "choice_n":md.get('n'),"scenario_n":case.get('n'),
     "domains":dict(dom),"complexity":dict(cplx),"scenarios":dict(scen),
     "languages":md.get('languages') or {},
     "subjects":md.get('subjects'),"target_domains":TARGET,
     "missing_domains":missing,"covered_domains":len([d for d in TARGET if not missing or d not in missing]),
     "simple":cplx.get('simple',0),"medium":cplx.get('medium',0),"complex":cplx.get('complex',0),
     "note":"选择题=C-Eval/MMLU + GSM8K；开放场景=rubric+human；不伪造 gold。"}
(ROOT/'docs/coverage_matrix_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('choice_n','scenario_n','covered_domains','missing_domains','simple','medium','complex')},ensure_ascii=False))
