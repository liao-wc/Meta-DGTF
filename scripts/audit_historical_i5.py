# -*- coding: utf-8 -*-
import glob, json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.formal.dgtf_core import validate_pack
rows=[]; files=sorted(set(glob.glob(str(ROOT/'outputs/*.packed.json'))+glob.glob(str(ROOT/'_audit_tmp/evidence/*.packed.json'))))
for f in files:
    try: d=json.loads(Path(f).read_text(encoding='utf-8'))
    except Exception: continue
    r=validate_pack(d); hard=r.get('hard_failures') or []
    rows.append({'pack':Path(f).name,'dir':'evidence' if 'evidence' in f else 'outputs',
                 'fidelity':r.get('fidelity'),'hard':hard})
out={'schema':'dgtf.historical_i5_audit.v1','n':len(rows),
     'n_clean':sum(1 for r in rows if not r['hard']),
     'n_fail':sum(1 for r in rows if r['hard']),
     'fails':[r for r in rows if r['hard']],
     'note':'全历史 outputs+evidence 审计；失败包不冒充通过，含已归档证据'}
(ROOT/'docs/historical_i5_audit_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:out[k] for k in ('n','n_clean','n_fail')},ensure_ascii=False))
for r in out['fails'][:8]: print(r['pack'],r['hard'])
