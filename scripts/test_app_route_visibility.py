# -*- coding: utf-8 -*-
from __future__ import annotations
from pathlib import Path
s=Path('dgtf_app/static/app.js').read_text(encoding='utf-8')
sv=Path('dgtf_app/server.py').read_text(encoding='utf-8')
assert '/readout$' in sv and 'roc.build_readout' in sv
idx=Path('dgtf_app/static/index.html').read_text(encoding='utf-8')
assert 'btn-new-version' in idx and 'hidden' in idx.split('btn-new-version')[1][:200]
assert '/api/app/version' in s and 'enterNewVersion' in s
assert '/api/app/restart' in s and 'restarted' in s
assert 'backend_changed' in s and 'needRestart' in s
assert 'busy' in s
assert 'btn.hidden = true' in s and 'btn.hidden = false' in s
css=Path('dgtf_app/static/style.css').read_text(encoding='utf-8')
assert "/api/dashboard" in s and "__dashLoaded" in s and 'justify-content:center;text-align:center' in css
assert 'c.outputs && c.outputs.count != null' in s
assert 'position:absolute;right:6px;top:50%' in css and 'max-width:92px' in css and '.version-hint{display:none' in css
assert '/api/readout/latest' in s and 'dash-readout' in s and 'dash-live-readout' in s
assert 'Live 读数 · 14 类' in s and '加载中…' in s
assert '_liveReadoutTimer' in s and 'setInterval' in s
assert '_dashboardRead' in s
assert '/api/readout/latest' in sv and 'roc.build_readout' in sv
assert 'backend_changed' in sv and 'runner.list_tasks' in sv
assert '/api/app/version' in sv and '/api/app/restart' in sv
assert '层调度（实际）' in s
assert 'executed_layers' in s
assert '已申请未执行' in s
assert 'policy 跳转' in s
assert 'dialectic 入口切换' in s
assert '帧 push/return' in s
assert '统一读数台' in s and '/readout' in s and 'renderReadout' in s
assert 'readout-dl' in s and '下载读数 JSON' in s
assert 'readout-filter' in s and 'data-readout-row' in s
assert 'readout-shot' in s and '/api/screenshot' in s
print('TOTAL 0 FAIL')
