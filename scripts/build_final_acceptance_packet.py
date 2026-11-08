# -*- coding: utf-8 -*-
"""P0 最终验收包：只汇总证据，不代替人类签署。"""
import json
from datetime import datetime
from pathlib import Path
ROOT=Path('.').resolve()
def load(p, default=None):
    try: return json.loads((ROOT/p).read_text(encoding='utf-8'))
    except Exception: return default if default is not None else {}
gate=load('docs/fidelity_gate_latest.json',{})
pack=load('docs/private_package_latest.json',{})
pending=[]
for f in sorted((ROOT/'docs/human_signoff_pending').glob('*.json'),key=lambda x:x.stat().st_mtime,reverse=True):
    try: d=json.loads(f.read_text(encoding='utf-8'))
    except Exception: continue
    pending.append({'run_id':d.get('run_id'),'question':d.get('question'),
                    'answer_source':d.get('answer_source'),'answer_status':d.get('answer_status'),
                    'route':d.get('route'),'solve_decision':d.get('solve_decision'),
                    'external_status':(d.get('external_validation') or {}).get('status'),
                    'hierarchy':(d.get('answer_hierarchy') or {}).get('schema'),
                    'artifact':bool((d.get('artifact_trace') or {}).get('md_sha256'))})
signed=load('docs/human_signoff_ledger.json',[])
_reco=next((x for x in pending if '1+1' not in str(x.get('question') or '')), None)
if not _reco:
    # 最后候选已签署后，从 signed 里取最近的真实项目问题
    for _sf0 in sorted((ROOT/'docs/human_signoff_signed').glob('*.json'),
                       key=lambda p:p.stat().st_mtime, reverse=True):
        try:
            _d0=json.loads(_sf0.read_text(encoding='utf-8'))
        except Exception:  # noqa: BLE001
            continue
        if '1+1' in str(_d0.get('question') or ''):
            continue
        _reco={'run_id':_d0.get('run_id'),'question':_d0.get('question'),
               'answer_source':_d0.get('answer_source'),'route':_d0.get('route')}
        break
if not _reco and pending:
    _reco=pending[0]
# 若推荐候选已经被人类签署，从 signed 文件读人类最终决定（不改签名）
_signed_candidate=None
if _reco:
    _sf=ROOT/'docs/human_signoff_signed'/(str(_reco.get('run_id'))+'.json')
    if _sf.is_file():
        try:
            _d=json.loads(_sf.read_text(encoding='utf-8'))
            _lab=str(_d.get('label') or '')
            _eff={'solved':'human_verified','partial':'human_partial','unsolved':'human_unsolved','rejected':'human_rejected'}.get(_lab,'human_signed')
            _signed_candidate={'run_id':_d.get('run_id'),'question':_d.get('question') or (_reco or {}).get('question'),'label':_lab,
                               'reviewer':_d.get('reviewer'),'signed_at':_d.get('signed_at'),
                               'comment':_d.get('comment'),'human_quality':_d.get('human_quality') or _eff,
                               'human_ready':_d.get('human_ready') if _d.get('human_ready') is not None else (_lab=='solved'),
                               'final_acceptance_packet_sha':_d.get('final_acceptance_packet_sha')}
        except Exception:  # noqa: BLE001
            _signed_candidate=None
_status=('human_signed_'+str(_signed_candidate.get('label'))) if _signed_candidate else 'awaiting_human_signoff'
ev={'schema':'dgtf.final_acceptance_packet.v1',
    'recommended_candidate':_signed_candidate or _reco,
    'signed_final_candidate':_signed_candidate,
    'generated_at':datetime.now().isoformat(timespec='seconds'),
    'status':_status,
    'app_version':'2.4.1','engine_version':'V2.4.0',
    'gate':{'pass':gate.get('pass'),'fail':gate.get('fail')},
    'package':{'sha256':pack.get('sha256'),'bytes':pack.get('bytes'),'public':False},
    'p1':{'early_solve':'completed','evidence':'docs/early_solve_latest.json'},
    'p2':{'benchmark_slice':'25 GSM8K cases','scheduler':'keep shadow','release':'not_allowed'},
    'p3':{'hygiene':'docs/output_library_hygiene_latest.json','pack_only':'App/API','decisions':'docs/answer_ready_false_decisions_latest.json'},
    'pending':pending,
    'signed_n':len(signed),
    'latest_signed':signed[-3:] if isinstance(signed,list) else [],
    'human_action':'请在 App → 人类签署 中选择一个待签产物，由人类签署人输入密码并选择 solved/partial/unsolved/rejected。',
    'note':'AI 不签署、不伪造人类结论；本包只供验收。'}
(ROOT/'docs/final_acceptance_packet_latest.json').write_text(json.dumps(ev,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({'pending_n':len(pending),'status':ev['status'],'gate':ev['gate'],'package':ev['package']['sha256'][:16]},ensure_ascii=False))
