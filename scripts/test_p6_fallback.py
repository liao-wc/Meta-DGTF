# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/real_p6_fallback_latest.json').read_text(encoding='utf-8-sig'))
assert d.get('schema')=='dgtf.real_p6_fallback.v1', d
dec=d['decision']
assert dec.get('stop') is False and dec.get('paused') is False, dec
assert dec.get('p6_no_ckpt_checkpoint') is True, dec
assert dec.get('checkpoint_only') is True and dec.get('action')=='continue', dec
assert '无快照' in str(dec.get('reason')), dec
print('TOTAL 0 FAIL P6 fallback: end+truncated+no ckpt becomes checkpoint, not stuck')
