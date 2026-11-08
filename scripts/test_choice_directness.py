# -*- coding: utf-8 -*-
import sys
sys.path.insert(0,'dgtf_engine')
from dgtf_v2.answer_directness import extract
q='下列说法正确的是____。\nA. 甲\nB. 乙\nC. 丙\nD. 丁\n请只输出最终选项字母。'
r=extract(q,'答案是 C。因为丙正确。')
assert r['applied'] and r['direct_answer']=='C',r
print('TOTAL 0 FAIL choice directness')
