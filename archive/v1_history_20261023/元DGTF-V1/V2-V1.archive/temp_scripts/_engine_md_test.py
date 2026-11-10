import importlib.util,json
from pathlib import Path
spec=importlib.util.spec_from_file_location('dgtf130','元DGTF-V1.30.0.py')
m=importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
d=json.loads(Path('outputs/20261022_113206_元DGTF是什么？.packed.json').read_text(encoding='utf-8',errors='replace'))
txt=m._render_landing_decision(d)
print('MD_LEN',len(txt))
print('ACTIONS_IN_MD',txt.count('**A'))
print('NOTDO_BLOCK', '### 五、不做什么' in txt)
print('HAS_ACTION_OBJECT', '**A1**' in txt)
print(txt[:400].replace('\n',' | '))
