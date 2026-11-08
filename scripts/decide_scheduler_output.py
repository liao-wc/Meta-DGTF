# -*- coding: utf-8 -*-
"""P2: 调度层质量/启用决定 + 发布准入决定（不启用、不发版）。"""
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
rev=json.loads((ROOT/'docs/scheduler_output_review_latest.json').read_text(encoding='utf-8'))
rows=rev.get('rows') or []
def lab(x):
    return ((x or {}).get('joint') or (x or {}).get('label') or '')
cur=Counter(lab(r.get('current')) for r in rows)
hyb=Counter(lab(r.get('hybrid')) for r in rows)
up=sum(1 for r in rows if lab(r.get('hybrid'))=='solved' and lab(r.get('current'))!='solved')
down=sum(1 for r in rows if lab(r.get('current'))=='solved' and lab(r.get('hybrid'))!='solved')
dec={'schema':'dgtf.output_scheduler_decision.v1','generated_at':datetime.now().isoformat(timespec='seconds'),
     'n':len(rows),'current':dict(cur),'hybrid':dict(hyb),'upgrades':up,'downgrades':down,
     'decision':'keep_shadow_not_enabled',
     'reason':'hybrid 无升级收益且使 %d 条 solved 降级；样本仅 %d 条 AI 盲评，不足以启用' % (down,len(rows)),
     'note':'调度层不启用；保留影子读数，未来扩样后再评估'}
(ROOT/'docs/output_scheduler_decision_latest.json').write_text(json.dumps(dec,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(dec,ensure_ascii=False,indent=2))
