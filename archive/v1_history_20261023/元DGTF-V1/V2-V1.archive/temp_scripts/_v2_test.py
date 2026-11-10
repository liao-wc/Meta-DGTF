import sys,json
sys.path.insert(0,'dgtf_app'); import server
for lim in [200,2000,999999]:
 r=server._v2_template_pareto('balanced',lim)
 rec=r.get('recommended') or {}
 print('LIMIT',lim,'N',r.get('n'),'REC',rec.get('template'),rec.get('quality'),rec.get('tokens'))
s=server._v2_shadow_status(0)
print('ROWS',s.get('n'),'UNIQ',s.get('unique_outcomes'),'TM',len(s.get('by_template') or {}))
