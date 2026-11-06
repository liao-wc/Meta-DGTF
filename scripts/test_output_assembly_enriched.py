# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/output_assembly_enriched_eval_latest.json').read_text(encoding='utf-8-sig'))
assert d['n']==20 and d['n_missing_total']==90 and d['n_with_evidence']==20, d
assert d['enriched_coverage_mean']>0.9, d
# 问题文本/问题标签会把覆盖做高；答案本体只有 27.1%
assert d['enriched_answer_only_coverage_mean']<0.40, d
assert d['label'].startswith('AI synthesized'), d
print('TOTAL 0 FAIL A+B synthesis: 90 answers, full metric97.6% but answer-only27.1%; not accepted')