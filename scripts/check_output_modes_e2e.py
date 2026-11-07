# -*- coding: utf-8 -*-
"""阶段12：full/replace/hybrid 模式端到端产物证据。"""
import glob,json,re
from pathlib import Path
ROOT=Path('.').resolve()
qs={'replace':'模式replace端到端','full':'模式full端到端','hybrid':'模式hybrid端到端'}
rows={}
for mode,q in qs.items():
    packs=sorted(glob.glob(str(ROOT/'outputs'/('*'+q+'.packed.json'))), key=lambda x:Path(x).stat().st_mtime, reverse=True)
    if not packs: raise SystemExit('missing '+mode)
    pk=Path(packs[0]); d=json.loads(pk.read_text(encoding='utf-8'))
    md=Path(str(pk).replace('.packed.json','.md')); txt=md.read_text(encoding='utf-8') if md.exists() else ''
    rows[mode]={'question':q,'pack':pk.name,'md':md.name,
                'output_mode':d.get('output_mode'),'applied':d.get('output_mode_applied'),
                'md_head':txt.splitlines()[:3],
                'has_legacy_v2':'v2 产物报告' in txt,
                'has_supplement':'调度补充' in txt,
                'has_material':'论证材料' in txt}
out={'schema':'dgtf.output_modes_e2e.v1','rows':rows,
     'note':'端到端模式证据；hybrid保留v2，full/replace替换为模式输出'}
(ROOT/'docs/output_modes_e2e_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:{'mode':v['output_mode'],'applied':v['applied'],'v2':v['has_legacy_v2'],'supp':v['has_supplement'],'mat':v['has_material']} for k,v in rows.items()},ensure_ascii=False))
