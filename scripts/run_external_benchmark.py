# -*- coding: utf-8 -*-
"""外部基准：用公开 GSM8K 题目跑当前引擎，按参考答案做确定性评分。"""
import argparse, json, re, subprocess, sys, time
from pathlib import Path
ROOT=Path('.').resolve()
ENGINE=ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py'
CONFIG=ROOT/'configs/本地模型-全链路.yaml'

def norm(x):
    s=str(x or '').strip().replace(',','').replace('$','').replace('。','').strip()
    s=re.sub(r'^[^\d\-+.]*','',s)
    s=re.sub(r'[^\d\-.]+$','',s)
    return s

def choose_md(question, started):
    cand=[]
    for p in (ROOT/'outputs/_e2e_local').glob('*.md'):
        try:
            if p.name.endswith('.legacy.md'): continue
            if started and p.stat().st_mtime < started-2: continue
            if p.read_text(encoding='utf-8',errors='ignore').find(question[:40])>=0:
                cand.append(p)
        except Exception: pass
    return max(cand,key=lambda p:p.stat().st_mtime) if cand else None

def score_answer(answer, ref, full=None):
    a=str(answer or ''); r=str(ref or ''); text=str(full or a)
    strict = bool(a and norm(a)==norm(r))
    contains = False
    if r:
        try:
            contains = re.search(r'(?<![\d.])'+re.escape(norm(r))+r'(?![\d.])', text.replace(',','')) is not None
        except Exception:
            contains = norm(r) in text.replace(',','')
    return ('pass' if contains else 'fail'), strict, contains

def run_case(c, timeout):
    t0=time.time()
    cmd=[sys.executable,str(ENGINE),'-c',str(CONFIG),'--mode','fast','--rounds','1',
         '--no-self-check','--self-check-mode','off','--dual-judge-mode','local',
         '--web','off','--thinking','off','--max-minutes','2','--max-tokens','12000',
         '--quiet','--standalone-answer',c['question']+' 只给最终数字。']
    p=subprocess.run(cmd,cwd=str(ROOT),capture_output=True,text=True,timeout=timeout)
    md=choose_md(c['question'],t0)
    answer=''; score_text=''
    if md:
        txt=md.read_text(encoding='utf-8',errors='ignore')
        m=re.search(r'\|\s*结论\s*\|\s*([^\n|]+)',txt)
        if m: answer=m.group(1).strip()
        score_text=txt
    ref=str(c.get('reference') or '')
    score,strict,contains=score_answer(answer,ref,score_text) if p.returncode==0 and (score_text or answer) else ('error',False,False)
    return {'id':c['id'],'question':c['question'],'reference':ref,'answer':answer[:500],
            'score':score,'strict_pass':strict,'contains_reference':contains,
            'seconds':round(time.time()-t0,1),'returncode':p.returncode,
            'md':str(md.relative_to(ROOT)) if md else '','source':c.get('source'),
            'source_url':c.get('source_url')}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--cases',default='benchmarks/external_v1/cases.json')
    ap.add_argument('--out',default='docs/external_benchmark_latest.json')
    ap.add_argument('--timeout',type=int,default=180)
    ap.add_argument('--reuse',action='store_true',help='score existing newest outputs; do not rerun engine')
    ap.add_argument('--keep-signoff',action='store_true',help='keep pending signoff requests created by benchmark runs')
    a=ap.parse_args()
    cases=json.loads((ROOT/a.cases).read_text(encoding='utf-8'))
    started=time.time()
    results=[]
    for c in cases['cases']:
        print('RUN',c['id'],flush=True)
        if a.reuse:
            md=choose_md(c['question'],0)
            answer=''; score_text=''
            if md:
                txt=md.read_text(encoding='utf-8',errors='ignore')
                m=re.search(r'\|\s*结论\s*\|\s*([^\n|]+)',txt)
                if m: answer=m.group(1).strip()
                score_text=txt
            sc,strict,contains=score_answer(answer,str(c.get('reference') or ''),score_text)
            results.append({'id':c['id'],'question':c['question'],'reference':c.get('reference'),'answer':answer[:500],
                            'score':sc,'strict_pass':strict,'contains_reference':contains,'seconds':0,'returncode':0,
                            'md':str(md.relative_to(ROOT)) if md else '', 'source':c.get('source'),'source_url':c.get('source_url')})
            continue
        try: results.append(run_case(c,a.timeout))
        except subprocess.TimeoutExpired:
            results.append({'id':c['id'],'question':c['question'],'reference':c.get('reference'),
                            'answer':'','score':'timeout','seconds':a.timeout,'returncode':None,
                            'source':c.get('source'),'source_url':c.get('source_url')})
    cleaned=0
    if not a.keep_signoff and not a.reuse:
        pd=ROOT/'docs/human_signoff_pending'
        if pd.is_dir():
            for f in pd.glob('*.json'):
                try:
                    if f.stat().st_mtime >= started-2:
                        f.unlink(); cleaned += 1
                except Exception: pass
    n=len(results); passed=sum(1 for r in results if r['score']=='pass')
    strict=sum(1 for r in results if r.get('strict_pass'))
    out={'schema':'dgtf.external_benchmark_run.v1','name':cases.get('name'),
         'source':cases.get('source_url'),'authority':'external_reference',
         'run_type':('reuse_existing_outputs' if a.reuse else 'fresh_engine_run'),
         'human_reference':False,'n':n,'pass':passed,'fail':n-passed,
         'strict_pass':strict,'score':round(passed/n,4) if n else 0,
         'metric':'reference_answer_present (strict_pass separate)',
         'signoff_requests_cleaned':cleaned,
         'results':results,
         'note':'GSM8K public questions; reference answers are external; engine answer parsed deterministically; no AI judge'}
    (ROOT/a.out).write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'n':n,'pass':passed,'fail':n-passed,'score':out['score']},ensure_ascii=False))
if __name__=='__main__': main()
