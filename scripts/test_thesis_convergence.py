# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/thesis_convergence_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.thesis_convergence_simulation.v1', d
assert int(d.get('n_scenarios') or 0)==5000, d
real=d.get('real') or {}
assert real.get('final_answer_candidate.json',{}).get('converged') is True, real
assert real.get('committed_answer_probe.json',{}).get('converged') is True, real
assert real['final_answer_candidate.json']['coverage']==1.0
print('TOTAL 0 FAIL thesis convergence real 1.0, synthetic 5000')
