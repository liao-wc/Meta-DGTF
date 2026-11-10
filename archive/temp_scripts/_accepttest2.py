import sys
sys.path.insert(0,'dgtf_app')
import server
calls={'gate':0,'acc':0,'commit':0,'dsh':0}
server._changed_since=lambda before,fp: ['x']
server._run_fast_gate=lambda: (calls.__setitem__('gate',calls['gate']+1) or {'ok':calls['gate']>=3,'tail':'g'})
server._targeted_acceptance=lambda ch: (calls.__setitem__('acc',calls['acc']+1) or {'ok':calls['acc']>=3,'checks':[]})
server._auto_commit=lambda *a,**k: (calls.__setitem__('commit',calls['commit']+1) or {'committed':True,'changed':['x'],'commit_hash':'abc'})
def dsh(task,sid='',**kw):
 calls['dsh']+=1
 return {'ok':True,'session_id':'s1','conversation_id':'c%d'%calls['dsh'],'events':[]}
server._run_dsh_agent=dsh
p={'id':'p1','plan':'修改 x 文件并验证 fast_gate，验收通过','task':{'title':'t'},'session_id':''}
r=server._repair_with_acceptance(p,max_attempts=3)
print('OK',r['ok'],'calls',calls,'attempts',len(r['attempts']),'convs',r['conversation_ids'])
assert calls['dsh']==3 and calls['commit']==1 and r['ok']
p2={'id':'p2','plan':'x','task':{'title':'t'}}
calls.update(gate=0,acc=0,commit=0,dsh=0)
server._run_fast_gate=lambda:{'ok':False,'tail':'fail'}
r2=server._repair_with_acceptance(p2,max_attempts=2)
print('FAIL_OK',r2['ok'],'commit',calls['commit'],'attempts',len(r2['attempts']))
assert calls['commit']==0 and not r2['ok']
print('ACCEPTANCE_LOOP_OK')
