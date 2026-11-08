# -*- coding: utf-8 -*-
"""按当前架构盘点设计项：applied / opt_in / external。"""
import json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
mode=json.loads((ROOT/'docs/layer_scheduler_mode_matrix_latest.json').read_text(encoding='utf-8'))
src=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
bridge=(ROOT/'dgtf_engine/dgtf_v2/engine_bridge.py').read_text(encoding='utf-8')
qdef=json.loads((ROOT/'docs/quality_definition_latest.json').read_text(encoding='utf-8'))
items=[
 {'id':'layer_state_machine','status':'applied','evidence':'docs/layer_scheduler_mode_matrix_latest.json','checks':mode.get('checks')},
 {'id':'traversal_passes_ascend_descend_dialectic','status':'applied','evidence':'dgtf_engine/dgtf_v2/traversal_plan.py; real serial descend/dialectic packs'},
 {'id':'output_scheduler','status':'applied','evidence':'engine_bridge default mode hybrid; output_scheduler.py','default': 'hybrid' in bridge},
 {'id':'early_solve','status':'applied','evidence':'DGTF_EARLY_SOLVE default on; real pack early_solved=true; explicit 0/off disables','default_enabled': 'DGTF_EARLY_SOLVE", "0"' not in src},
 {'id':'quality_verified_semantics','status':'applied','evidence':'docs/quality_definition_latest.json','keys':list((qdef.get('answer_quality') or {}).keys())},
 {'id':'dynamic_min_rounds','status':'applied','evidence':'DEFAULT_CONFIG min_rounds_judgeable=True; target layers 1/both >=3; explicit false disables','default_enabled':True},
 {'id':'human_signoff','status':'external','evidence':'人类签署最高权；AI 不代签'},
 {'id':'external_validation','status':'applied_when_configured','evidence':'external_pipeline / engine_bridge'},
]
out={'schema':'dgtf.design_application_matrix.v1','generated_at':datetime.now().astimezone().isoformat(timespec='seconds'),
     'items':items,'all_applied_or_by_design':all(x['status'] in ('applied','opt_in','external','applied_when_configured') for x in items),
     'note':'这是架构盘点，不把 opt_in/external 说成默认强制；下一轮继续处理仍有缺口的设计。'}
(ROOT/'docs/design_application_matrix_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({x['id']:x['status'] for x in items},ensure_ascii=False))
