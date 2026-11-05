# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/big_spiral_switch_converge_replay_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.big_spiral_switch_converge_replay.v1', d
assert d.get('live') is False, d
r=d['result']; assert r['stop'] is True and r['attempts']==2, r
assert [x['route'] for x in r['tried']]==['descend','dialectic_descend'], r['tried']
assert r['tried'][0]['stop'] is False and r['tried'][1]['stop'] is True, r
assert '未收敛' in str(d['first_decision'].get('reason')), d['first_decision']
assert '命题收敛' in str(d['second_decision'].get('reason')), d['second_decision']
print('TOTAL 0 FAIL real-pack replay: checkpoint -> state switch -> converged stop')
