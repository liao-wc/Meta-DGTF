import sys,os,json
sys.path.insert(0,'dgtf_app'); sys.path.insert(0,'.')
import server
r=server._project_context('元DGTF四层 EML 调度')
print('OK',r.get('ok'),'METHOD',r.get('retrieval_method'),'CIT',len(r.get('citations') or []),'LAYERS',list((r.get('layer_contexts') or {}).keys()))
os.environ['DGTF_CONTEXT_EXTERNAL']='0'
r2=server._project_context('元DGTF四层')
print('BLOCK',r2.get('external_allowed'),r2.get('policy'),len(r2.get('imported_sources') or []),len(r2.get('knowledge_sources') or []))
