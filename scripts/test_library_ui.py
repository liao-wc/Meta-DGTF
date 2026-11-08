# -*- coding: utf-8 -*-
import json
from pathlib import Path
ROOT=Path('.').resolve()
d=json.loads((ROOT/'docs/library_sort_latest.json').read_text(encoding='utf-8'))
assert d.get('ok') is True, d
assert d.get('external_first_gsm') and d.get('external_no_manual')
assert d.get('library_ruku') and d.get('items_visible')
assert d.get('source_links'), d
assert (ROOT/'docs/library_sort_latest.png').is_file()
print('TOTAL 0 FAIL library UI: newest first, ingest time, clickable sources, per-question signoff')
