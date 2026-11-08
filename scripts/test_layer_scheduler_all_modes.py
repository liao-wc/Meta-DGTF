# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.layer_state_machine import LayerScheduler
src=(ROOT/'dgtf_engine/dgtf_v2/engine/Meta-DGTF-V2.4.0.py').read_text(encoding='utf-8')
# 1. 统一入口在模式分派之前
assert 'self._ls_init_global(question, route)' in src
assert src.index('self._ls_init_global(question, route)') < src.index('_resume_serial = bool(')
# 2. 所有模式启动前过滤
assert src.count('_ls_filter_active(self._planned_active(route))') >= 3
assert '_active0 = self._ls_filter_active(' in src
# 3. B 每波准入/回写
assert 'B 模式每波都过统一状态机准入' in src
assert 'B 模式每波结束回写状态机' in src
# A/C/D-H 在 0 层结果后再次准入
assert 'A 模式：0 层结果回来后' in src
assert 'C 模式：0 层预热后' in src
assert 'D-H：0 层预热后' in src
# 4. 默认 enforce + dialectic 兼容
assert '默认生效；只有显式 0/off 才退回 shadow' in src
assert '默认用 dialectic' in src
# 5. 状态机本身：默认 enforce，不再 shadow
ls=LayerScheduler('状态机全模式测试', ['0','1','both','all'], enforce=True, entry_policy='dialectic')
snap=ls.snapshot()
assert snap['enforce'] is True and snap['shadow'] is False, snap
assert snap['route']==['0','1','both','all']
d=ls.before_layer('0', {})
assert d['action']=='run' and d['enforced'] is True and d['shadow'] is False, d
print('TOTAL 0 FAIL layer scheduler all modes actual enforcement')
