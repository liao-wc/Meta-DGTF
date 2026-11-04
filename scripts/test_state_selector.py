# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.state_selector import select
fails=[]
def ck(name,cond,detail=""):
    print(("PASS " if cond else "FAIL ")+name+(("  "+str(detail)) if (not cond and detail) else ""))
    if not cond: fails.append(name)
f=select('水的沸点是多少',{'qtype':'fact','evidence_ready':True})
ck('已知事实只选 1',f['selected_layers']==['1'],f['selected_layers'])
ck('事实执行前提补 0',f['execution_route']==['0','1'],f['execution_route'])
c=select('两套方案冲突，是否必须二选一？',{'qtype':'conflict','tension':True})
ck('冲突选 both', 'both' in c['selected_layers'], c['selected_layers'])
ck('冲突不凭空造 all', 'all' not in c['selected_layers'], c['selected_layers'])
d=select('请综合成本与风险给出最终决策',{'qtype':'decision','decision_needed':True})
ck('决策选 all', d['selected_layers']==['all'],d['selected_layers'])
ck('决策执行补 0/1/both', d['execution_route']==['0','1','both','all'],d['execution_route'])
b=select('证据不足时是否应下结论？',{'qtype':'boundary','unknown':True})
ck('边界保留 0', '0' in b['selected_layers'], b['selected_layers'])
ck('本地辅助标记', d['local_model_role']=='auxiliary_only')
ck('不是固定路线', f['fixed_route'] is False)
print('TOTAL',len(fails),'FAIL')
raise SystemExit(0 if not fails else 1)

