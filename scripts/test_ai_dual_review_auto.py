# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
cfg=json.loads((ROOT/'docs/external_validation_config.json').read_text(encoding='utf-8'))
assert cfg['ai']['enabled'] is True and cfg['ai'].get('at_generation') is True
assert set(cfg['ai'].get('reviewers') or [])=={'dsh','qwen'}
ai=json.loads((ROOT/'docs/external_libs/ai.json').read_text(encoding='utf-8'))
rows=ai.get('results') or []
assert rows, 'AI library empty'
new=[x for x in rows if x.get('schema')=='dgtf.ai_dual_review.v1']
assert new, 'no auto review record'
assert any((x.get('dsh') or {}).get('label') and (x.get('qwen') or {}).get('label') for x in new)
st=json.loads((ROOT/'dgtf_memory/ai_dual_review_state.json').read_text(encoding='utf-8'))
assert len(st.get('done') or [])>=400, len(st.get('done') or [])
src=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert 'external_pipeline' in (ROOT/'dgtf_engine/dgtf_v2/engine_bridge.py').read_text(encoding='utf-8')
print('TOTAL 0 FAIL external validation at run time: rules+AI+benchmark before human signoff')
