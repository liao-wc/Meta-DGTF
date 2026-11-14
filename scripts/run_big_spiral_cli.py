# -*- coding: utf-8 -*-
"""自动大螺旋外层换路 CLI：dry/real 两种模式。

一次尝试 = 一个引擎子进程；读 solve_decision；checkpoint 后换路。
"""
import argparse, json, os, subprocess, sys, time, uuid
from pathlib import Path
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT))
sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.big_spiral_runner import BigSpiralRunner
from dgtf_v2.route_selector import (select_next_route, select_confident_portfolio,
                               select_dgtf_oracle, select_dgtf_oracle_fused)
from dgtf_v2.concurrency import QuestionLock
from dgtf_v2.solve_contract import decide_stop

CANDIDATES=[
 {'route':'descend','policy':'descend','entry':'1','cli':'1,0'},
 {'route':'ascend','policy':'ascend','entry':'0','cli':'0,1'},
 {'route':'dialectic_descend','policy':'dialectic','entry':'descend','cli':'1,0,1,both,all'},
 {'route':'dialectic_ascend','policy':'dialectic','entry':'ascend','cli':'0,1,0,both,all'},
]
_ENGINE_PACKS=[]

# DeepSeek 官方价目（2026-11-14 抓取）：USD / 1M tokens
_PRICING = {
    'flash': {'cache_hit': 0.003, 'cache_miss': 0.15, 'output': 0.6,
              'peak': {'cache_hit': 0.006, 'cache_miss': 0.3, 'output': 1.2}},
    'pro': {'cache_hit': 0.022, 'cache_miss': 0.66, 'output': 1.98,
            'peak': {'cache_hit': 0.044, 'cache_miss': 1.32, 'output': 3.96}},
}
_PRICING_SOURCE = 'https://api-docs.deepseek.com/quick_start/pricing'
# 官方中间价快照：PBOC 授权中国外汇交易中心 2026-11-13 公布 1 USD = 6.7152 CNY
_FX_USD_CNY = {'rate': 6.7152, 'pair': 'USD/CNY', 'date': '2026-11-13',
               'source': 'PBOC/CFETS 人民币汇率中间价'}


def estimate_cost(usage, model='', ts=None):
    """Return official-price USD estimate; CN holidays are not excluded."""
    import time as _t
    m = str(model or '').lower()
    tier = 'pro' if ('v4-pro' in m or 'pro-' in m) else 'flash'
    ts = float(ts or _t.time())
    gm = _t.gmtime(ts)
    peak = gm.tm_wday < 5 and ((1 <= gm.tm_hour < 4) or (6 <= gm.tm_hour < 10))
    p = _PRICING[tier]['peak'] if peak else _PRICING[tier]
    au = usage.get('api_usage') or {}
    hit = int(au.get('prompt_cache_hit_tokens') or 0)
    miss = int(au.get('prompt_cache_miss_tokens') or 0)
    out = int(au.get('completion_tokens') or 0)
    search = int(au.get('search_calls') or 0)
    fetch = int(au.get('fetch_calls') or 0)
    usd = (hit * p['cache_hit'] + miss * p['cache_miss']
           + out * p['output']) / 1_000_000.0
    usd += (search + fetch) * 0.75 / 1000.0
    _fx = _FX_USD_CNY
    return {'cost_usd': round(usd, 6),
            'cost_cny': round(usd * float(_fx['rate']), 4),
            'cost_method': 'official_pricing_usd_pboc_fx',
            'pricing_source': _PRICING_SOURCE, 'pricing_tier': tier,
            'peak': bool(peak), 'model': str(model or ''),
            'fx_rate': _fx['rate'], 'fx_pair': _fx['pair'],
            'fx_date': _fx['date'], 'fx_source': _fx['source'],
            'fx_note': 'PBOC/CFETS central parity snapshot, not real-time trading rate',
            'cache_hit_tokens': hit, 'cache_miss_tokens': miss,
            'output_tokens': out, 'search_calls': search, 'fetch_calls': fetch}


def run_engine(cand, question, dry=True, max_tokens=20000, max_minutes=3, resume_ckpt='', web='off'):
    _rid = 'run_%s_%s_%s' % (time.strftime('%Y%m%d_%H%M%S'), os.getpid(),
                                uuid.uuid4().hex[:8])
    env=dict(os.environ)
    env['DGTF_RUN_ID']=_rid
    env['DGTF_OUTER_LOCK']='1'
    env['DGTF_SELECTOR']=str(os.environ.get('DGTF_SELECTOR') or 'dgtf_oracle_fused')
    env.update({'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8',
                'PYTHONPATH':str(ROOT)+os.pathsep+str(ROOT/'dgtf_engine'),
                'DGTF_LAYER_SCHEDULER':'on','DGTF_TRAVERSAL_POLICY':cand['policy'],
                'DGTF_DIALECTIC_ENTRY':cand['entry'],'DGTF_JUMP_AUTO':'off',
                'DGTF_LAYER_ONE_ROUND':'1'})
    if dry:
        env['DGTF_DRY_LAYERS']='1'
    log=ROOT/'_audit_tmp'/('big_spiral_'+cand['route']+'.out')
    cmd=[sys.executable,'-u',str(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.1.py'),
         question,'--config','dgtf_config.yaml','--route',cand['cli'],
         '--rounds','1','--web',str(web or 'off'),'--max-tokens',str(max_tokens),'--max-minutes',str(max_minutes)]
    if resume_ckpt:
        cmd += ['--resume-ckpt',str(resume_ckpt)]
    with open(log,'w',encoding='utf-8',errors='replace') as f:
        rc=subprocess.call(cmd,cwd=str(ROOT),env=env,stdout=f,stderr=subprocess.STDOUT)
    # 按本次 DGTF_RUN_ID 找自己的包，避免并发抢 latest。
    packs=sorted((ROOT/'outputs').glob('*.packed.json'),key=lambda p:p.stat().st_mtime,reverse=True)
    pack={}
    _fallback={}
    for _p in packs:
        try: _d=json.loads(_p.read_text(encoding='utf-8'))
        except Exception: continue
        # 跳过外层包装产物（含 result 键），避免把上一次 CLI 包装误当引擎包。
        if 'result' in _d: continue
        if not _fallback: _fallback=_d
        if str(_d.get('id') or '')==_rid:
            pack=_d; break
    # 找不到本次 run_id 时不再回退到旧包：宁可缺用量，也不把别的跑次算到本跑次。
    if pack:
        try:
            from dgtf_v2.dgtf_oracle import DGTFOracle
            DGTFOracle().observe_result(pack)
        except Exception:
            pass
    if pack.get('paused'):
        from dgtf_v2.ckpt_binding import bind_resume_ckpt
        _ck=bind_resume_ckpt(pack,ROOT/'outputs/_run_ckpt')
        if _ck:
            pack['_resume_ckpt']=_ck
    q=pack.get('quality') or {}; g=(pack.get('layer_scheduler') or {}).get('goal') or {}
    ans=str((q.get('answer_summary') or {}).get('answer') or '')
    d=decide_stop(pack.get('route_answer_audit'),pack.get('thesis_audit'),ans,
                  bool(q.get('answer_ready')),False,bool(g.get('reached_end')),
                  bool(pack.get('paused')),bool((pack.get('budget') or {}).get('hard_hit')),
                  bool(pack.get('_resume_ckpt')))
    pack['solve_decision']=d
    return {'pack':pack,'rc':rc,'decision':d,'question':question,'route':cand['route']}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--question',default='大螺旋外层零成本验证')
    ap.add_argument('--max-attempts',type=int,default=4)
    ap.add_argument('--web',choices=['on','off'],default='off')
    ap.add_argument('--real',action='store_true')
    ap.add_argument('--max-tokens',type=int,default=0)
    ap.add_argument('--max-minutes',type=float,default=0)
    ap.add_argument('--out',default='')
    ap.add_argument('--selector',choices=['heuristic','dgtf_oracle','dgtf_oracle_fused','portfolio'],default='dgtf_oracle_fused')
    ap.add_argument('--resume-max-tokens',type=int,default=600000)
    ap.add_argument('--resume-max-minutes',type=float,default=10)
    ap.add_argument('--budget-tier',choices=['low','medium','high'],default='medium')
    ap.add_argument('--first-max-tokens',type=int,default=0)
    ap.add_argument('--first-max-minutes',type=float,default=0)
    a=ap.parse_args()
    dry=not a.real
    os.environ['DGTF_SELECTOR']=a.selector
    _tier={'low':(120000,5),'medium':(400000,10),'high':(900000,20)}[a.budget_tier]
    if not a.max_tokens: a.max_tokens=_tier[0]
    if not a.max_minutes: a.max_minutes=_tier[1]
    _mt=a.max_tokens or (20000 if dry else 400000)
    _mm=a.max_minutes or (3 if dry else 8)
    started=time.time()
    def call(cand):
        mt=_mt; mm=_mm
        if cand.get('attempt')==1 and a.first_max_tokens:
            mt=int(a.first_max_tokens); mm=float(a.first_max_minutes or _mm)
        if cand.get('resume'):
            mt=max(_mt,int(a.resume_max_tokens or 0))
            mm=max(_mm,float(a.resume_max_minutes or 0))
        _pack=run_engine(cand,cand['question'],dry=dry,max_tokens=mt,max_minutes=mm,
                          resume_ckpt=cand.get('resume_ckpt',''),web=a.web)['pack']
        try:
            _ENGINE_PACKS.append(_pack)
        except Exception:
            pass
        return _pack
    def resume(cand):
        return call(cand)
    _sel = {'heuristic':select_next_route,'dgtf_oracle':select_dgtf_oracle,
            'dgtf_oracle_fused':select_dgtf_oracle_fused,
            'portfolio':select_confident_portfolio}[a.selector]
    runner=BigSpiralRunner(call,CANDIDATES,max_attempts=a.max_attempts,
                           selector=_sel,resume_route=resume)
    _lock=QuestionLock(ROOT/'outputs/_locks',a.question,timeout=0)
    if not _lock.acquire():
        print(json.dumps({'error':'question_lock_busy','question':a.question},ensure_ascii=False))
        return
    try:
        res=runner.run(a.question)
    finally:
        _lock.release()
    import hashlib as _hashlib
    _final = (res or {}).get('final') or {}
    _sd = _final.get('solve_decision') or {}
    _ready = bool(_sd.get('has_answer') and _sd.get('thesis_converged'))
    _ep = _ENGINE_PACKS[-1] if _ENGINE_PACKS else {}
    _eq = dict(_ep.get('quality') or {}) if isinstance(_ep, dict) else {}
    if _eq:
        _eq.setdefault('flags_normalized', {'source': 'engine_pack'})
        _ready = bool(_eq.get('answer_ready', _ready))
    else:
        _eq = {'answer_quality':('contract_complete' if _ready else 'unverified'),
               'answer_ready':_ready,
               'answer_ready_reason':str(_sd.get('reason') or ''),
               'flags_normalized':{'stop_reason':str(res.get('reason') or ''),
                                   'attempts':int(res.get('attempts') or 0)}}
    try:
        from dgtf_app import llm_credentials as _lc
        _model = _lc.model()
    except Exception:
        _model = ''
    _usage = {'llm_calls':int((_ep or {}).get('llm_calls') or 0),
              'llm_tokens':int((_ep or {}).get('llm_tokens') or 0),
              'llm_ops_calls':int((_ep or {}).get('llm_ops_calls') or 0),
              'llm_ops_tokens':int((_ep or {}).get('llm_ops_tokens') or 0),
              'llm_eval_calls':int((_ep or {}).get('llm_eval_calls') or 0),
              'llm_eval_tokens':int((_ep or {}).get('llm_eval_tokens') or 0),
              'api_usage':(_ep or {}).get('api_usage') or {},
              'budget':(_ep or {}).get('budget') or {},
              'cost_profile':str((_ep or {}).get('cost_profile') or ''),
              **estimate_cost({'api_usage':(_ep or {}).get('api_usage') or {}},
                              _model, started)}
    out={'schema':'dgtf.big_spiral_cli.v1','dry':dry,'result':res,
         'question':str(a.question),
         'question_hash':_hashlib.sha256(str(a.question).encode('utf-8')).hexdigest(),
         'wall_s':round(time.time()-started,3),
         'quality':_eq,
         'usage':_usage,
         'engine_pack_id':str((_ep or {}).get('id') or ''),
         'engine_pack_found':bool(_ep),
         'decision_trace':{'answer_ready':_ready},
         'provenance':{'runner':'scripts/run_big_spiral_cli.py','dry':bool(dry),
                       'attempts':int(res.get('attempts') or 0),
                       'engine_pack_id':str((_ep or {}).get('id') or ''),
                       'engine_pack_found':bool(_ep),
                       'ts':time.time()},
         'note':'外层换路；checkpoint 继续；solve/converged 停止'}
    _doc = a.out or ('big_spiral_cli_latest.json' if dry else 'big_spiral_real_latest.json')
    _p = Path(_doc) if (os.path.isabs(_doc) or '/' in _doc or '\\' in _doc) else ROOT/'docs'/ _doc
    _p.write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({k:out[k] for k in ('dry','wall_s')},ensure_ascii=False))
    print(json.dumps(res,ensure_ascii=False)[:2500])

if __name__=='__main__': main()
