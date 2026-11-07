# -*- coding: utf-8 -*-
from __future__ import annotations
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.standalone_synthesis import build_prompt
# 事实/数学题：直答，但仍保留材料未证与未证前提
p=build_prompt('q',['m'])
assert '材料未证' in p and '仍未证的前提' in p and '最终数字' in p, p
# 本体论题：保留推导步骤与未证观察约束
q=build_prompt('秩序与创造的关系是什么？',['m'])
assert '材料未证' in q and '未证观察' in q and '推导步骤' in q, q
print('TOTAL 0 FAIL')
