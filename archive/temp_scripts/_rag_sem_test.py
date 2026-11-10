import sys,time
sys.path.insert(0,'dgtf_app'); sys.path.insert(0,'.')
import server
t=time.time(); r=server._project_context('元DGTF四层 EML 调度')
print('SEC',round(time.time()-t,1),'METHOD',r.get('retrieval_method'),'SEM',len(r.get('semantic_sources') or []),'CIT',len(r.get('citations') or []))
print('SRC',(r.get('semantic_sources') or [])[:4])
