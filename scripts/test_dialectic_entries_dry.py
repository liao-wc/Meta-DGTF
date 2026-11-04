# -*- coding: utf-8 -*-
from __future__ import annotations
import json
from pathlib import Path
ROOT=Path('.').resolve()
desc=json.loads(next(ROOT.glob('docs/dry_evidence/20261105_073357_*.packed.json')).read_text(encoding='utf-8',errors='replace'))
asc=json.loads(next(ROOT.glob('docs/dry_evidence/20261105_073552_*.packed.json')).read_text(encoding='utf-8',errors='replace'))
dg=desc['layer_scheduler']['goal']; ag=asc['layer_scheduler']['goal']
assert dg['start_layers']==['1','0','1'] and dg['start_completed'] and dg['reached_end'], dg
assert desc['layer_scheduler']['executed_layers'][:3]==['1','0','1'], desc['layer_scheduler']['executed_layers']
assert ag['start_layers']==['0','1','0'] and ag['start_completed'] and ag['reached_end'], ag
assert asc['layer_scheduler']['executed_layers'][:3]==['0','1','0'], asc['layer_scheduler']['executed_layers']
out={'schema':'dgtf.dialectic_entries_dry.v1','descend':{'pack':Path(next(ROOT.glob('docs/dry_evidence/20261105_073357_*.packed.json'))).name,'goal':dg,'executed':desc['layer_scheduler']['executed_layers'],'tokens':desc.get('llm_tokens')},'ascend':{'pack':Path(next(ROOT.glob('docs/dry_evidence/20261105_073552_*.packed.json'))).name,'goal':ag,'executed':asc['layer_scheduler']['executed_layers'],'tokens':asc.get('llm_tokens')},'dry_layers':True}
p=ROOT/'docs/dialectic_entries_dry_latest.json'; p.write_text(json.dumps(out,ensure_ascii=False,indent=1),encoding='utf-8')
print('TOTAL 0 FAIL both dialectic entry prefixes dry')
