# -*- coding: utf-8 -*-
"""读数台头部四灯回归：0/1/both/all、默认绿、当前层蓝、运行日志解析。"""
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parent.parent
idx=(ROOT/'dgtf_app/static/index.html').read_text(encoding='utf-8')
js=(ROOT/'dgtf_app/static/app.js').read_text(encoding='utf-8')
css=(ROOT/'dgtf_app/static/style.css').read_text(encoding='utf-8')
assert 'id="layer-lights"' in idx
for e in ('0','1','both','all'):
    assert 'data-entry="%s"' % e in idx
assert 'setLayerLights' in js and 'syncLayerLightsVisibility' in js
assert 'active_layer' in js
assert '.layer-lights' in css and '.layer-lights .ll.on i' in css
sys.path.insert(0,str(ROOT/'dgtf_app')); sys.path.insert(0,str(ROOT))
import engine_runner as er
raw='【0】修行 DGTF\n【1】研究 DGTF\n【both】对撞 DGTF\n'
assert er._active_layer_from_log(raw,False)=='both'
assert er._active_layer_from_log(raw,True)==''
assert er._active_layer_from_log(raw+'   ⏹ 螺旋停止（第 2 圈）\n',False)==''
print('TOTAL 0 FAIL 读数台四灯: 0/1/both/all + active_layer + stop/green + CSS/JS')
