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
assert 'openSignoffLib' in js and 'selectSigned' in js and 'function selectSignoff(' in js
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
# ★ 2026-12-26（2.16.663）派发表判据：data-sig-action 动态调用的每个函数
#   必须在 app.js 里有定义。2.16.606 曾误删 selectSignoff ⇒ 待签署产物点不开，
#   而 DOM id 门禁看不见这类动态调用。
import re as _re
_dispatch = _re.search(
    r"document\.addEventListener\('click',\s*function\s*\(e\)\s*\{\s*"
    r"const b = e\.target && e\.target\.closest \? e\.target\.closest\('\[data-sig-action\]'\) : null;.*?"
    r"const a = b\.getAttribute\('data-sig-action'\);(.*?)\n\}\);",
    js, _re.S)
assert _dispatch, 'signoff action dispatch block missing'
_targets = _re.findall(r"a === '([^']+)'\)\s*([A-Za-z_$][\w$]*)\s*\(", _dispatch.group(1))
assert len(_targets) >= 15, 'dispatch target sample too small: %d' % len(_targets)
_missing = [fn for _act, fn in _targets
            if not _re.search(r"(?:async\s+)?function\s+" + _re.escape(fn) + r"\s*\(", js)]
assert not _missing, 'signoff action handler undefined: ' + repr(_missing)
# 变异体自检：删掉 selectSignoff 定义必须判红
_mut = js.replace('function selectSignoff(id) {', 'function selectSignoff__mut(id) {', 1)
assert _mut != js
_mut_missing = [fn for _act, fn in _targets
                if not _re.search(r"(?:async\s+)?function\s+" + _re.escape(fn) + r"\s*\(", _mut)]
assert 'selectSignoff' in _mut_missing, 'mutation did not turn gate red'
print('TOTAL 0 FAIL signoff App module: sidebar button + sheet + GET/POST endpoints'
      + ' + ' + str(len(_targets)) + ' action handlers defined')