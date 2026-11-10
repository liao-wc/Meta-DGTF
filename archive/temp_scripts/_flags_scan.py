from pathlib import Path; import json, collections, re
files=sorted(Path('outputs').glob('*.packed.json'), key=lambda p:p.stat().st_mtime, reverse=True)
flags=['probe_link_dangling','duty_short','candidates_backfilled','expand_imbalanced','position_all_same_structural','too_many_amp_candidates','unsaid_overused','all_closure_unavailable','ing_rephrased_direct','no_amp_at_all','all_closure_gaps','polarity_all_same_structural','probe_no_target_covered','expand_imbalanced_benign','action_incomplete','not_do_missing','layer1_duty_short','layer1_citation_low','layer1_adjudication_noise','all_actions_missing','context_web_on_demand','facet_empty','tools_calls']
print('FILES',len(files))
hits=collections.defaultdict(list)
for f in files[:120]:
 try: txt=f.read_text(encoding='utf-8',errors='replace')
 except: continue
 for fl in flags:
  if fl in txt: hits[fl].append(f.name)
for fl in flags:
 print(fl, len(hits[fl]), hits[fl][:2])
print('LATEST',files[0].name if files else '')
