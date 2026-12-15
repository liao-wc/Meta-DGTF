# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2 import answer_at_stop as a
orig=a._call
import os
os.environ['DGTF_API_KEY']='test-key'
os.environ['DGTF_BASE_URL']='https://example.invalid/v1'
a._load_env=lambda: None
a._call=lambda base,key,text: (json.dumps({'answer':'此刻可用答案：证据不足，不能判定；需核实铜鼎归属与墓葬背景。','tension':'疑现 vs 已证','residual_risk':'材料为空','falsifier':'若发现官方发掘记录明确铜鼎属该墓，则改判。'},ensure_ascii=False), None)
try:
    r={'question':'M39号墓葬疑现随葬铜鼎说明了什么？','answer_summary':{'answer':'','answer_ready':False},'quality':{'coverage':0.0},'views':{}}
    out=a.synthesize(r)
    assert out.get('ok'), out
    assert r['answer_summary']['answer']
    assert r['answer_summary']['answer_source']=='native_at_stop'
    assert r['answer_summary']['answer_status']=='partial_at_stop'
    assert r['answer_summary']['answer_contract']['falsifier']
    r2={'standalone_answer':{'answer':'外部综合答案'},'answer_summary':{'answer':''}}
    out2=a.external_fallback(r2)
    assert out2.get('ok') and r2['answer_summary']['answer_source']=='external_synthesis_fallback'
finally:
    a._call=orig
src=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 'answer_at_stop import synthesize' in src
assert src.find('answer_at_stop import synthesize') < src.find('from dgtf_v2.engine_bridge import enrich_oracle_panel')
print('TOTAL 0 FAIL answer at stop: native contract + external fallback before external validation')
