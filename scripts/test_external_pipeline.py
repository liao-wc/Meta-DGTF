# -*- coding: utf-8 -*-
import json, sys, tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2 import external_pipeline as ep
from dgtf_v2.human_signoff import make_request
# evidence from a real synchronous run
ev=json.loads((ROOT/'docs/external_pipeline_latest.json').read_text(encoding='utf-8'))
assert ev.get('completed') and ev['ai'].get('dsh',{}).get('label') and ev['benchmark'].get('strict_pass')
# deterministic unit: rules+AI+benchmark complete before request
orig_ai,orig_bench,orig_append=ep._ai_review,ep._benchmark,ep._append_ai
orig_guard,orig_record=ep._guardian,ep._record_guardian
orig_ailib,orig_benchlib,orig_ruleslib=ep.AI_LIB,ep.BENCH_LIB,ep.RULES_LIB
_epdir=Path(tempfile.mkdtemp()); ep.AI_LIB=_epdir/'ai.json'; ep.BENCH_LIB=_epdir/'bench.json'; ep.RULES_LIB=_epdir/'rules.json'
try:
    ep._ai_review=lambda q,a: ({'label':'solved','reason':'unit'},{'label':'solved','reason':'unit'})
    ep._benchmark=lambda q,a: ({'status':'ready','name':'unit-bench','matched_case_id':'c1','reference':'4','strict_pass':True,'contains_reference':True,'source_url':'https://example.invalid','ingested_at':'2026-11-08T00:00:00'})
    ep._append_ai=lambda *a,**k: None
    ep._guardian=lambda q,a,v: {'status':'pass','reason':'unit guardian','authority':'dsh_agent_guardian','completed_at':'2026-11-08T00:00:00'}
    ep._record_guardian=lambda *a,**k: None
    res={'id':'run_pipeline_unit','question':'2+2?','answer_summary':{'answer':'4'},
         'retrieval':{'urls':['https://example.invalid/official']},
         'quality':{'answer_ready_reason':'已声明不确定性'}}
    ep.validate_at_generation(res)
    val=res.get('external_validation') or {}
    assert val.get('external_validation_completed') is True
    assert (val.get('guardian') or {}).get('status')=='pass'
    assert (val.get('ai') or {}).get('dsh',{}).get('label')=='solved'
    assert (val.get('benchmark') or {}).get('strict_pass') is True
    _rules=json.loads(ep.RULES_LIB.read_text(encoding='utf-8'))
    assert _rules.get('results') and _rules['results'][0].get('run_id')=='run_pipeline_unit'
    assert _rules['results'][0].get('status')=='pass'
    req=make_request({'id':'run_pipeline_unit','question':'2+2?','answer_summary':{'answer':'4'},
                      'external_validation':val,'artifact_trace':{}},
                     pending_dir=Path(tempfile.mkdtemp()),persist=False)
    assert req['external_validation'].get('external_validation_completed') is True
    assert (req.get('external_validation_modules') or {}).get('ai')
finally:
    ep._ai_review,ep._benchmark,ep._append_ai=orig_ai,orig_bench,orig_append
    ep._guardian,ep._record_guardian=orig_guard,orig_record
    ep.AI_LIB,ep.BENCH_LIB,ep.RULES_LIB=orig_ailib,orig_benchlib,orig_ruleslib
# integration order: bridge before publication/signoff
eng=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
assert 'external_pipeline' in (ROOT/'dgtf_engine/dgtf_v2/engine_bridge.py').read_text(encoding='utf-8')
assert 'enrich_oracle_panel' in eng and 'make_request' in eng
br=json.loads((ROOT/'docs/external_bridge_latest.json').read_text(encoding='utf-8'))
assert br.get('ok') and br.get('status') and br.get('authority')
print('TOTAL 0 FAIL external validation at generation: rules+AI+benchmark complete before human signoff')
