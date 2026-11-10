import json
from pathlib import Path
from dgtf_v2.evidence import from_search_hits, answer_from_evidence
d=json.loads(Path('outputs/20261022_195840_Python中len函数的作用.packed.json').read_text(encoding='utf-8',errors='replace'))
wr=d['pools']['1']['web_results']
hits=[{'title':'','url':x.get('url') or '','snippet':x.get('claim') or ''} for x in wr if isinstance(x,dict) and x.get('claim')]
evs=from_search_hits(hits)
print('ANS',repr(answer_from_evidence(evs,'Python 中 len() 函数的作用是什么？')[:300]))
for e in evs:
 if e.official: print('OFF',e.evidence_id,e.domain,repr(e.snippet[:120]))
