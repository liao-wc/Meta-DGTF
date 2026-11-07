# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
ledger=json.loads((ROOT/'docs/human_signoff_ledger.json').read_text(encoding='utf-8'))
row=next((x for x in ledger if '没有形成完整的回答' in str(x.get('comment') or '')), None)
assert row, 'formal comment row missing'
assert row.get('comment') and '没有形成完整的回答' in row.get('comment'), row.get('comment')
assert (row.get('signature') or {}).get('alg')=='ed25519-human', row.get('signature')
signed=json.loads((ROOT/('docs/human_signoff_signed/'+str(row.get('run_id'))+'.json')).read_text(encoding='utf-8'))
assert signed.get('comment')==row.get('comment')
assert (signed.get('signature') or {}).get('alg')=='ed25519-human'
ev=json.loads((ROOT/'docs/signoff_comment_ui_latest.json').read_text(encoding='utf-8'))
assert ev.get('comment_shown') is True and ev.get('human_signed') is True
assert ev.get('ordered') is True, ev.get('order')
assert (ROOT/'docs/signoff_comment_ui.png').is_file()
print('TOTAL 0 FAIL signoff comment shown in signed detail; human signature preserved')
