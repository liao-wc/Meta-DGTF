import os,sys
os.environ['DGTF_CONTEXT_EXTERNAL']='0'
sys.path.insert(0,'dgtf_app'); sys.path.insert(0,'.')
import server
r=server._project_context('元DGTF四层 EML')
print('EXTERNAL',r.get('external_allowed'),'POLICY',r.get('policy'),'SEM',len(r.get('semantic_sources') or []),'KNOW',len(r.get('knowledge_sources') or []),'IMP',len(r.get('imported_sources') or []))
print('HAS_PRIVACY', '外部上下文已禁用' in str(r.get('text') or ''))
