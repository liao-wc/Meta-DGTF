# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.early_solve import evaluate
r={'question':'q','answer_summary':{'answer':'整合后的回答：A与B在此统一。保留的张力：A与B仍有冲突。残余风险：证据不足。证伪条件：若新证据出现则推翻。'},'views':{}}
o=evaluate(r,strict=False,allow_llm=False)
assert o['solved'] is True, o
bad=evaluate({'question':'q','answer_summary':{}},strict=False,allow_llm=False)
assert bad['solved'] is False and bad['reason']=='empty_answer', bad

eng=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert '_early_solve_check(entry, question)' in eng
assert 'DGTF_EARLY_SOLVE' in eng
assert 'bool(result.get("early_solved"))' in eng
assert 'self._early_solve_payload' in eng

print('TOTAL 0 FAIL early solve gate')
