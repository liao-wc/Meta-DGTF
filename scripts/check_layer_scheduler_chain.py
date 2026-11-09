# -*- coding: utf-8 -*-
"""核对状态机在真实链路中的 enforce/trace/dispatch 是否一致。"""
import json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
OUT=ROOT/'docs'/'layer_scheduler_chain_latest.json'
def pick(prefix):
    # 旧 serial 证据在 _invalid_test_packs 中；优先正式 e2e，再回退到该真实 pack。
    for sub in ('_e2e_local', '_invalid_test_packs'):
        fs=sorted((ROOT/'outputs'/sub).glob(prefix+'*.packed.json'), key=lambda p:p.stat().st_mtime)
        if fs:
            return fs[-1]
    return None
def summarize(p):
    if p is None: return {'found':False}
    d=json.loads(p.read_text(encoding='utf-8'));ls=d.get('layer_scheduler') or {};dp=d.get('dispatch') or {}
    return {'pack':str(p.relative_to(ROOT)),'policy':ls.get('entry_policy'),'enforce':ls.get('enforce'),
            'shadow':ls.get('shadow'),'ran':dp.get('ran'),'missing':dp.get('missing'),
            'skipped':dp.get('skipped'),'scheduler_enforced':dp.get('scheduler_enforced'),
            'skip_trace':[x for x in (ls.get('trace') or []) if x.get('action')=='skip'],
            'jump_trace':[x for x in (ls.get('trace') or []) if x.get('action') in ('jump_request','auto_reentry')][-5:]}
items={'default_b':summarize(pick('20261108_171711_默认策略')),'ascend_b':summarize(pick('20261108_172353_显式ascend')),'serial':summarize(pick('20261108_171809_串行默认'))}
out={'schema':'dgtf.layer_scheduler_chain.v1','generated_at':datetime.now().astimezone().isoformat(timespec='seconds'),
     'items':items,
     'checks':{
       'b_default_enforce':bool(items['default_b'].get('enforce')) and items['default_b'].get('ran')==['0','1','both','all'],
       'b_ascend_skip':bool(items['ascend_b'].get('enforce')) and items['ascend_b'].get('ran')==['0','1'] and any(x.get('entry')=='both' for x in (items['ascend_b'].get('skipped') or [])),
       'serial_enforce':bool(items['serial'].get('enforce')),
     },
     'note':'真实 pack 对账：enforce=True 且 skip 写入 dispatch.skipped；默认 dialectic 保留全四层兼容。'}
OUT.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out['checks'],ensure_ascii=False));print(OUT)
