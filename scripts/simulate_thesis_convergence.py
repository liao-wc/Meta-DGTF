# -*- coding: utf-8 -*-
"""整体命题收敛仿真：真实候选答案 + 5000 个合成删减变体。"""
import json, random, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.thesis_contract import audit_thesis

def main():
    docs=ROOT/'docs'
    real={}
    for name in ('final_answer_candidate.json','committed_answer_probe.json'):
        p=docs/name
        if p.exists():
            d=json.loads(p.read_text(encoding='utf-8'))
            real[name]=audit_thesis(d.get('answer',''), d.get('question',''))
    # 合成删减变体：4 个结构块随机保留
    blocks={
      'thesis':'当前最佳假设：创造与秩序互为相位，秩序是创造的可复述残留。',
      'boundary':'适用边界：只到可观察记录与具体场域，不推到普遍因果。',
      'falsifier':'证伪条件：若找不到可观察反例，则命题被推翻。',
      'residual':'残余风险：锚点选择会带来偏差。',
    }
    rng=random.Random(20261105); rows=[]
    keys=list(blocks)
    for i in range(5000):
        keep=[k for k in keys if rng.random()<0.6]
        text='\n'.join(blocks[k] for k in keep)
        a=audit_thesis(text,'合成问题')
        rows.append({'keep':keep,'coverage':a['coverage'],'converged':a['converged']})
    conv=sum(1 for r in rows if r['converged'])
    out={'schema':'dgtf.thesis_convergence_simulation.v1',
         'n_scenarios':len(rows),'n_converged':conv,
         'coverage_avg':round(sum(r['coverage'] for r in rows)/len(rows),4),
         'real':real,'samples':rows[:5],
         'note':'结构仿真；不证明命题真实'}
    (docs/'thesis_convergence_simulation_latest.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'n_scenarios':len(rows),'n_converged':conv,'coverage_avg':out['coverage_avg']},ensure_ascii=False))
    print('real',json.dumps({k:{'converged':v['converged'],'coverage':v['coverage'],'missing':v['missing']} for k,v in real.items()},ensure_ascii=False))

if __name__=='__main__': main()
