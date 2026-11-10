from pathlib import Path
import json
p=Path('outputs/20261022_113206_元DGTF是什么？.packed.json'); d=json.loads(p.read_text(encoding='utf-8',errors='replace'))
p1=(d.get('pools') or {}).get('1') or {}
print('DECLOG',json.dumps(p1.get('decidability_log'),ensure_ascii=False)[:1200])
print('VIEWAUD',json.dumps((d.get('views',{}).get('1',{}) or {}).get('decidability_audit'),ensure_ascii=False)[:500])
print('COUNTS',sum(len(x.get('citations') or []) for x in (p1.get('sub_questions') or [])))
