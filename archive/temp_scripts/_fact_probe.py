import json
from pathlib import Path
for name in ['20261022_091935_用一句话说明元DGTF的修行层作用.packed.json']:
 p=Path('outputs')/name
 try: d=json.loads(p.read_text(encoding='utf-8',errors='replace'))
 except Exception as e: print('ERR',e); continue
 print('DEC',json.dumps(d.get('decision_trace'),ensure_ascii=False)[:1200])
 print('FACT',json.dumps(d.get('fact_contract'),ensure_ascii=False)[:1200])
 print('Q',json.dumps(d.get('quality'),ensure_ascii=False)[:1500])
