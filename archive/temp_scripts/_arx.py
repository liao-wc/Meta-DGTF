import sys;sys.path.insert(0,'.')
from dgtf_app.server import _arxiv_refresh
r=_arxiv_refresh(['event memory','multi-agent scheduling'],limit=2)
print('N',len(r));print([(x['title'][:60],x['url']) for x in r])
