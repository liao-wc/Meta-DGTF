# -*- coding: utf-8 -*-
import json, sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.route_selector import select_confident_portfolio
from dgtf_v2.big_spiral_runner import DEFAULT_CANDIDATES
d=json.loads((ROOT/'docs/route_portfolio_simulation_latest.json').read_text(encoding='utf-8-sig'))
assert d['by_policy']['confidence']['success_rate'] >= d['by_policy']['fixed']['success_rate']-0.005
assert d['by_policy']['confidence']['avg_attempts'] < d['by_policy']['fixed']['avg_attempts']-0.15
pack={'layer_scheduler':{'state':{'unknown_n':0,'threads_both':3,'answers1':0}},
      'quality':{'answer_summary':{'answer':'a'}},
      'route_answer_audit':{'coverage':0.5},'thesis_audit':{'converged':False}}
pick=select_confident_portfolio(pack,[],DEFAULT_CANDIDATES)
assert str(pick['route']).startswith('dialectic'), pick
pick2=select_confident_portfolio({'layer_scheduler':{'state':{'unknown_n':0,'threads_both':0,'answers1':0}}},
                                 [{'route':'descend'}],DEFAULT_CANDIDATES)
assert str(pick2['route'])!='descend', pick2  # 弱信号下选未尝试
print('TOTAL 0 FAIL confident portfolio: fixed-level success, fewer attempts')
