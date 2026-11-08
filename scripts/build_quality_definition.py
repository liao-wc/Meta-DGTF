# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.quality_definition import definition
d=definition()
(ROOT/'docs/quality_definition_latest.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'schema':d['schema'],'qualities':list(d['answer_quality']),'readiness':list(d['readiness'])},ensure_ascii=False))
