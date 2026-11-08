# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
ev=json.loads((ROOT/'docs/dsh_agent_guardian_pipeline_latest.json').read_text(encoding='utf-8'))
assert ev.get('ok') and ev.get('runner')=='app-dsh-headless'
assert ev.get('guardian_status') in ('pass','partial','fail')
assert ev.get('agent_session_id','').startswith('session-')
assert (ev.get('self_eval') or {}).get('label') in ('solved','partial','unsolved')
end=json.loads((ROOT/'docs/dsh_agent_guardian_endpoint_latest.json').read_text(encoding='utf-8'))
assert end.get('ok') and end.get('session_id','').startswith('session-')
cfg=json.loads((ROOT/'docs/external_validation_config.json').read_text(encoding='utf-8'))['guardian']
assert cfg.get('runner')=='app-dsh-headless'
src=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert '/api/external/guardian/agent' in src and '_run_dsh_agent_raw' in src
pipe=(ROOT/'dgtf_engine/dgtf_v2/external_pipeline.py').read_text(encoding='utf-8')
assert '_guardian_app' in pipe and 'app-dsh-headless' in pipe
page=json.loads((ROOT/'docs/dsh_guardian_page_latest.json').read_text(encoding='utf-8'))
assert page.get('ok') and page.get('runner')=='app-dsh-headless' and page.get('fields',0)>=6
print('TOTAL 0 FAIL DSH Agent guardian: App headless endpoint -> engine pipeline -> self-eval')
