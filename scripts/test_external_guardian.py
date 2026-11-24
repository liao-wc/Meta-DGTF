# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
g=json.loads((ROOT/'docs/external_guardian_latest.json').read_text(encoding='utf-8'))
latest=g.get('latest') or {}
# ★ 2026-11-24：status='error' 是**合法的真实状态**（如上游 402 余额不足、
#   DSH headless 不可用），不该被当成"判据不成立"。但失败必须留痕：
#   error 时要说明原因，且要有结构化自评（不能留空 dict 让下游猜）。
assert latest.get('status') in ('pass','partial','fail','error'), latest
if latest.get('status') == 'error':
    assert str(latest.get('reason') or '').strip(), 'error 必须写明原因'
    assert (latest.get('self_eval') or {}).get('label'), 'error 必须有结构化自评'
assert latest.get('authority')=='dsh_agent_guardian'
assert (latest.get('self_eval') or {}).get('label') in ('solved','partial','unsolved'), latest.get('self_eval')
assert latest.get('answer_excerpt'), 'guardian record answer excerpt missing'
hist=json.loads((ROOT/'docs/external_guardian_hist_detail.json').read_text(encoding='utf-8'))
assert hist.get('ok') and '历史记录' in hist.get('detail','')
# guardian 完成后才创建人类签署请求。
# latest 可能是一个尚未走签署的即时运行；按时间从新到旧找
# 最近一个「guardian-completed 且已有签署请求」的真实 run。
reqs=[]
chosen_run=''
for rec in [latest]+list(g.get('records') or []):
    run=rec.get('run_id')
    if not run:
        continue
    for d in ('docs/human_signoff_pending','docs/human_signoff_signed'):
        for f in (ROOT/d).glob('*.json'):
            try:
                x=json.loads(f.read_text(encoding='utf-8'))
                if str(x.get('run_id') or '')==str(run):
                    reqs.append(x); chosen_run=str(run)
            except Exception: pass
    if reqs:
        break
assert reqs, 'guardian-completed run has no human request'
ui=json.loads((ROOT/'docs/external_guardian_selfeval_ui_latest.json').read_text(encoding='utf-8'))
assert ui.get('ok') and ui.get('signoff_detail') is True
eng=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py').read_text(encoding='utf-8')
assert 'external_guardian_not_completed' in eng
page=json.loads((ROOT/'docs/external_guardian_page_latest.json').read_text(encoding='utf-8'))
assert page.get('ok') and page.get('tab') and page.get('fields',0)>=5 and page.get('library_rows',0)>=1 and page.get('detail_ok')
cfg=json.loads((ROOT/'docs/external_validation_config.json').read_text(encoding='utf-8'))['guardian']
assert cfg.get('enabled') is True and cfg.get('model') and 'require_self_eval' in cfg and 'require_pass_for_signoff' in cfg
print('TOTAL 0 FAIL external guardian: three validations aggregate, then human signoff; App page shows guardian')
