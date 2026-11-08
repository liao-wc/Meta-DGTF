# -*- coding: utf-8 -*-
from pathlib import Path
ROOT=Path('.').resolve()
idx=(ROOT/'dgtf_app/static/index.html').read_text(encoding='utf-8')
js=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
css=(ROOT/'dgtf_app/static/style.css').read_text(encoding='utf-8')
srv=(ROOT/'dgtf_app/server.py').read_text(encoding='utf-8')
assert 'data-sheet="view-signoff"' in idx and 'id="view-signoff"' in idx, 'nav/section missing'
assert '人类签署' in idx
assert 'loadSignoff' in js and 'submitSignoff' in js and '/api/signoff/sign' in js
assert 'openSignoffLib' in js and 'selectSigned' in js
assert '待签署库' in idx and '已签署库' in idx
assert 'signoff-tab-pending' in idx and 'signoff-pending-count' in idx and 'signoff-tab-signed' in idx
assert 'data-sig-action' in idx and 'data-sig-action' in js
assert '_sigAutoHtml' in js and '自动验证详情' in js and '已签署详情' in js
assert '已签署 · ' in js and "querySelector('#detail')" in js
assert 'submitSignoffPage' in js and 'submit-page' in js
assert 'signoff-password-page' in js and 'type=\"password\"' in js
assert 'sig-label' in js and 'sig-partial' in css
assert '可信时间戳' in js and '_sigSummaryHtml' in js and '_sigHierarchyHtml' in js
assert '_sigHumanEffectiveHtml' in js and '人类签署权威结论' in js
assert 'signoff-search' in js and 'signoff-label-filter' in js and 'prev_hash' in js
assert 'x.question' in js and 'req.question' in js
assert '_sigOverallComment' in js and '综合评语' in js
assert '产物追溯' in js and 'md_sha256' in js and 'packed_sha256' in js
css=(ROOT/'dgtf_app/static/style.css').read_text(encoding='utf-8')
assert 'signoff-hint' in css and 'font-size: 12px' in css and '#9aa0a6' in css
assert 'class="signoff-hint"' in js
assert 'onclick="selectSignoff' not in js
assert '/api/signoff/pending' in srv and '/api/signoff/sign' in srv
print('TOTAL 0 FAIL signoff App module: sidebar button + sheet + GET/POST endpoints')