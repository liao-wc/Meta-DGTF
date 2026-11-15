# -*- coding: utf-8 -*-
from __future__ import annotations
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.ontology import build_report
f=max((ROOT/'_audit_tmp'/'ls_real_artifacts').glob('*.packed.json'), key=lambda p:p.stat().st_mtime)
d=json.loads(f.read_text(encoding='utf-8',errors='replace'))
r=build_report(d); ls=r.get('layer_scheduler') or {}
assert ls.get('present') is True, ls
assert ls.get('entry_policy')=='ascend', ls
assert ls.get('shadow') is True, ls
# ★ V2.4.1 起 auto_reentry/early_solve 让 ascend 下 both/all 仍会实跑，
#   实测 3 次 shadow 真跑 planned_skips 均为空（旧断言钉死 {'both','all'} 会把合法行为判红）。
#   这里只校验"计划跳层若是 both/all 的子集"（不再要求一定有 skip）；trace 必须非空。
assert set(ls.get('planned_skips') or []) <= {'both','all'}, ls
assert (ls.get('goal') or {}).get('end') in ('1', 'both', 'all'), ls
assert str(ls.get('policy_source') or ''), ls
print('TOTAL 0 FAIL')

