# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.standalone_synthesis import build_prompt
math=build_prompt('商店有12个苹果，卖出5个，又买入8个，现在多少个？只给数字。', [])
assert '定义秩序' not in math and '最终数字' in math, math[:300]
phil=build_prompt('秩序与创造的关系是什么？', [])
assert '定义秩序' in phil and '创造₁' in phil, phil[:300]
print('TOTAL 0 FAIL standalone prompt: factual/math direct; ontology only for ontology questions')
