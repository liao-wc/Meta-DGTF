# -*- coding: utf-8 -*-
import sys
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.concurrency import QuestionLock
a=QuestionLock(ROOT/'outputs/_locks','并发锁测试A',timeout=0)
b=QuestionLock(ROOT/'outputs/_locks','并发锁测试A',timeout=0)
c=QuestionLock(ROOT/'outputs/_locks','并发锁测试B',timeout=0)
assert a.acquire() is True
assert b.acquire() is False
assert c.acquire() is True
a.release(); c.release()
assert b.acquire() is True; b.release()
print('TOTAL 0 FAIL concurrency lock mutual exclusion same-question, parallel different-question')