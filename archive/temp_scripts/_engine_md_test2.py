import os,importlib.util,json
from pathlib import Path
os.environ.setdefault('DGTF_API_KEY','sk-smoke-test-key')
print('A',flush=True)
spec=importlib.util.spec_from_file_location('dgtf130','元DGTF-V1.30.1.py')
m=importlib.util.module_from_spec(spec)
import sys
sys.modules['dgtf130']=m
spec.loader.exec_module(m)
print('B',m.__version__,flush=True)
d=json.loads(Path('outputs/20261022_113206_元DGTF是什么？.packed.json').read_text(encoding='utf-8',errors='replace'))
txt=m._render_landing_decision(d)
print('MD',len(txt),txt.count('**A'),'不做什么' in txt,flush=True)
