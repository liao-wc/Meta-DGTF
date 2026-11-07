# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.answer_directness import extract
# numeric explicit request
r=extract('Josh 买房 80000，装修 50000，增值 150%，利润多少？只给最终数字。',
         '修复后价值=80000×(1+150%)=200000，总成本=80000+50000=130000，故利润=70000。可反驳条件……')
assert r['applied'] and r['direct_answer']=='70000', r
# already short
r=extract('2+2 等于几？只给数字。','4。')
assert r['applied'] and r['direct_answer']=='4', r
r=extract('商店题？只给最终数字。','18\n\n关键理由：每枚2美元。')
assert r['applied'] and r['direct_answer']=='18', r
# normal philosophical question must not be changed
r=extract('宇宙为什么存在？','无法给出终极原因；只能悬置。')
assert r['applied'] is False, r
# direct request but no numeric answer -> unchanged
r=extract('利润多少？只给最终数字。','材料不足，无法判定。')
assert r['applied'] is False, r
from dgtf_v2.report_v2 import render_report_v2
md=render_report_v2({'question':'利润多少？只给最终数字。','answer_summary':{'answer':'利润=70000。可反驳条件……'},'decision_trace':{}})
assert '| 结论 | 70000 |' in md, md[:300]
print('TOTAL 0 FAIL answer directness: explicit numeric extraction, report conclusion normalized, no semantic fabrication')
