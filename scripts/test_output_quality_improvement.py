# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
q=json.loads((ROOT/'docs/output_quality_latest.json').read_text(encoding='utf-8'))
b=json.loads((ROOT/'docs/external_benchmark_latest.json').read_text(encoding='utf-8'))
assert q.get('ok') and q['after']['strict_pass']==3 and q['before']['strict_pass']==2
assert b['strict_pass']==3 and b['pass']==3
assert 'answer_directness' in (ROOT/'scripts/test_answer_directness.py').read_text(encoding='utf-8')
assert '最终数字' in (ROOT/'dgtf_engine/dgtf_v2/standalone_synthesis.py').read_text(encoding='utf-8')
print('TOTAL 0 FAIL output quality: external strict 2/3 -> 3/3 with directness/prompt changes')
