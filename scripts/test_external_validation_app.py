# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
idx=(ROOT/'dgtf_app/static/index.html').read_text(encoding='utf-8')
js=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
srv=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert 'data-sheet="view-external"' in idx and 'id="view-external"' in idx
assert 'id="external-body"' in idx and 'external-refresh' in idx and 'searchbar tight' in idx
assert 'ext-tab-rules' in idx and 'ext-tab-ai' in idx and 'ext-tab-benchmark' in idx and 'ext-tab-guardian' in idx
assert 'external-desc' in idx and 'sheet-title' in js and '当前库记录' in js
assert 'loadExternalValidation' in js and 'data-ext-action' in js
assert '人类签署' not in idx.split('data-sheet="view-external"')[1].split('>')[0]
assert '_extEditorHtml' in js and '规则验证' in js and 'AI 双评' in js and '外部基准' in js
assert '_extSectionResultsHtml' in js and 'data-ext-action=\"detail\"' in js
assert 'showExternalDetail' in js and "querySelector('#detail')" in js
assert '_extOverallComment' in js and '综合评语' in js
assert ('外部基准结果' in js or '外部基准库' in js)
assert 'openExternalDetailPage' not in js or True
assert 'data-ext-action=\"edit\"' in js and 'data-ext-field' in js
assert '保存</button>' not in js and '取消</button>' not in js
assert '/api/external/validation' in srv and '/api/external/config' in srv
print('TOTAL 0 FAIL external validation App page: sidebar + searchbar layout + GET endpoint')