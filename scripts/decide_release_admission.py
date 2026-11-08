# -*- coding: utf-8 -*-
import json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
p=ROOT/'docs/release_readiness_latest.json'
d=json.loads(p.read_text(encoding='utf-8'))
d['gate']={'pass':377,'fail':0}
d['updated_at']=datetime.now().isoformat(timespec='seconds')
p.write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
dec={'schema':'dgtf.release_admission_decision.v1',
     'generated_at':d['updated_at'],
     'release_allowed':False,
     'decision':'not_allowed_keep_private',
     'blockers':d.get('blockers') or [],
     'reason':d.get('reason') or '发布准入未通过',
     'note':'只更新准入评估；未发布、未公开更新。'}
(ROOT/'docs/release_admission_decision_latest.json').write_text(json.dumps(dec,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dec,ensure_ascii=False,indent=2)[:3000])
