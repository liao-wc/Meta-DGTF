# -*- coding: utf-8 -*-
import json,os,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
td=Path(tempfile.mkdtemp()); kp=td/'knowledge.jsonl'; kp.write_text('',encoding='utf-8')
os.environ['DGTF_KNOWLEDGE_PATH']=str(kp)
from dgtf_v2.dgtf_oracle import DGTFOracle
o=DGTFOracle()
p={'question':'如何设计退路？','pools':{'1':{'sub_questions':[{'question':'如何设计退路？','weight':1,'decidability':'undecidable'}]}},'layer_scheduler':{'state':{'unknown_n':3,'answers1':0}}}
def fetcher(qs):
    kp.write_text(json.dumps({'query':qs[0] if qs else '','content':'退路可用备选方案定义','url':'http://x'},ensure_ascii=False)+'\n',encoding='utf-8')
    return [{'url':'http://x'}]
pr=o.probe(p,refresh=True,fetcher=fetcher)
assert pr['refreshed'] is True and pr['n']>=1, pr
assert any(h.get('layer')=='knowledge' for h in pr['hits']), pr
print('TOTAL 0 FAIL probe refresh fetches new evidence then re-reads knowledge')