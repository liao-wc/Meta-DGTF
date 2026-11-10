import urllib.parse
import json,urllib.request
B='http://127.0.0.1:8765'
def post(p,d):
 req=urllib.request.Request(B+p,data=json.dumps(d).encode(),headers={'Content-Type':'application/json'},method='POST')
 with urllib.request.urlopen(req,timeout=60) as r:return json.loads(r.read().decode())
imp=post('/api/library/import',{'files':[{'name':'rag_probe.txt','content':'元DGTF 本地资料库 RAG 测试文档。四层是修行、研究、对撞、元；EML 是事件记忆；这份文件应被项目上下文检索到。'}]})
print('IMPORT',json.dumps(imp,ensure_ascii=False)[:800])
with urllib.request.urlopen(B+'/api/project/context?q='+urllib.parse.quote('本地资料库 RAG 四层'),timeout=30) as r:
 d=json.loads(r.read().decode())
print('SOURCES',d.get('imported_sources'),'KNOW',len(d.get('knowledge_sources') or []),'CHARS',d.get('chars'))
print('HAS_LOCAL','rag_probe.txt' in json.dumps(d,ensure_ascii=False))
