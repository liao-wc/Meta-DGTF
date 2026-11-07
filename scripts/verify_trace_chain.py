# -*- coding: utf-8 -*-
"""验证签署账本链/签名/产物哈希。"""
import json,sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.trace_verify import verify_ledger, verify_artifacts
led=verify_ledger(); art=verify_artifacts()
out={'schema':'dgtf.trace_verify_report.v1','ledger':led,'artifacts':art}
(ROOT/'docs/trace_verify_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'ledger_ok':led['ok'],'signed':led['signed'],'n':led['n'],'artifacts_ok':art['ok']},ensure_ascii=False))
sys.exit(0 if led['ok'] and art['ok'] else 1)
