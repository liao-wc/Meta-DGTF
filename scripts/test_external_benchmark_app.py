# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
lib=json.loads((ROOT/'docs/external_libs/benchmark.json').read_text(encoding='utf-8'))
ext=[x for x in (lib.get('results') or []) if str(x.get('source') or '').startswith('external:GSM8K')]
assert len(ext)>=3, ext
assert all(x.get('source_url') and x.get('reference') for x in ext)
app=json.loads((ROOT/'docs/external_benchmark_app_latest.json').read_text(encoding='utf-8'))
assert app.get('ok') and app.get('external_rows')==3 and app.get('manual_button_removed')
# pending or signed benchmark signoff must exist
reqs=[]
for d in ('docs/human_signoff_pending','docs/human_signoff_signed'):
    for f in (ROOT/d).glob('external_benchmark_*.json'):
        try: reqs.append(json.loads(f.read_text(encoding='utf-8')))
        except Exception: pass
assert reqs, 'no external benchmark signoff request'
assert any((x.get('artifact_trace') or {}).get('benchmark_sha256') for x in reqs)
assert any(len(x.get('items') or [])==3 for x in reqs), 'benchmark request must include 3 per-question items'
ui=json.loads((ROOT/'docs/external_benchmark_signoff_detail.json').read_text(encoding='utf-8'))
assert ui.get('ok') and ui.get('items_visible') and ui.get('manual_button_removed')
print('TOTAL 0 FAIL external benchmark App trace: 3 external rows + pending/signed human request')
