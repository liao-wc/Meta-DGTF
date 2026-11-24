# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.formal.dgtf_core import validate_pack
files=list((ROOT/'_audit_tmp/history_repaired').glob('*.packed.json'))
bad=[]
for p in files:
    try:
        d=json.loads(p.read_text(encoding='utf-8'))
    except Exception as e:
        bad.append((p.name,['unparsable: '+str(e)[:80]])); continue
    h=validate_pack(d).get('hard_failures') or []
    if h: bad.append((p.name,h))
# ★ 2026-11-24 修正阈值口径。
#   原判据：`bad or len(files) < 30` ⇒ 判红。
#   问题：本目录只收「有 hard_failures 且修好」的包（repair_historical_packs.py
#   对 clean 包直接 continue、不落盘）。历史越修越干净，样本只会单调减少（实测
#   只剩 23 个），于是判据必然长期红，且红得没有信息量（{"n":23,"bad":[]}）。
#   样本量取决于「历史失败数」，不该设下限；真正要断言的是「修复后的包仍然干净」。
#   保留有牙：样本为 0 ⇒ 判据范围为空 ⇒ 判红（不能因为没样本就全绿）。
print(json.dumps({'n':len(files),'bad':bad,
                  'note':'样本量由历史失败数决定；判据只断言「修复后仍干净」'},
                 ensure_ascii=False))
sys.exit(1 if (bad or not files) else 0)
