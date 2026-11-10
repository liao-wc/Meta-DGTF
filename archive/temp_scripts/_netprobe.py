import urllib.request
for u in ['https://export.arxiv.org/api/query?search_query=all:%22event%20memory%22&max_results=1','https://api.semanticscholar.org/graph/v1/paper/search?query=event%20memory%20scheduling&limit=1&fields=title,url,abstract,externalIds']:
 try:
  req=urllib.request.Request(u,headers={'User-Agent':'Mozilla/5.0'})
  with urllib.request.urlopen(req,timeout=25) as r: print('OK',u,r.status,r.read(300))
 except Exception as e: print('ERR',u,repr(e))
