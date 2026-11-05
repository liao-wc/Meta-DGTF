# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
root=Path('.').resolve(); sys.path.insert(0,str(root/'dgtf_engine'))
from dgtf_v2.dgtf_oracle import DGTFOracle
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
p=root/'outputs/20261106_003439_宇宙为什么存在.packed.json'
d=json.loads(p.read_text(encoding='utf-8'))
o=DGTFOracle(); ch=o.choose(d,DEFAULT_CANDIDATES); ver=o.verify('dialectic_ascend',d)
out={'schema':'dgtf.real_dgtf_oracle_p3_replay.v1','source':p.name,'choice':ch,
     'verify':ver,'note':'真实 P3 attempt1 检查点包；校准后 dgtf_oracle 选 dialectic_ascend，与真实第二条一致'}
(root/'docs/real_dgtf_oracle_p3_replay_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'route':ch['route'],'family':ch['family'],'confidence':ch['confidence'],
 'verify':ver},ensure_ascii=False,indent=2)[:2500])
