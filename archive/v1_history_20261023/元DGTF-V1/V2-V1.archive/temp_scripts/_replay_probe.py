import json
d=json.load(open('reports/goal_quality_replay.json',encoding='utf-8'))
for r in d['rows']:
 if '091935' in r['file'] or '091812' in (r.get('question') or ''):
  print(json.dumps(r,ensure_ascii=False,indent=1)[:3000])
print('MISMATCH',[(r['file'],r['raw_answer_ready'],r['process_ready']) for r in d['rows'] if r['raw_answer_ready'] and not r['process_ready']][:10])
