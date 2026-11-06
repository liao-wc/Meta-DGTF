# -*- coding: utf-8 -*-
import json, os, subprocess, sys, time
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
# 两个不同问题 dry 并发，各自输出
env=dict(os.environ); env.update({'PYTHONUTF8':'1','PYTHONIOENCODING':'utf-8',
 'PYTHONPATH':str(ROOT)+os.pathsep+str(ROOT/'dgtf_engine')})
outs=[ROOT/'_audit_tmp/concurrency_A.json',ROOT/'_audit_tmp/concurrency_B.json']
for p in outs:
    if p.exists(): p.unlink()
procs=[
 subprocess.Popen([sys.executable,'scripts/run_big_spiral_cli.py','--question','并发场景A','--max-attempts','1','--out',str(outs[0])],cwd=str(ROOT),env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True),
 subprocess.Popen([sys.executable,'scripts/run_big_spiral_cli.py','--question','并发场景B','--max-attempts','1','--out',str(outs[1])],cwd=str(ROOT),env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True),
]
for p in procs: p.communicate(timeout=240)
assert all(p.returncode==0 for p in procs), [p.returncode for p in procs]
ds=[json.loads(p.read_text(encoding='utf-8')) for p in outs]
assert all(d.get('dry') is True for d in ds)
ids=[d.get('result',{}).get('attempts') for d in ds]
assert ids==[1,1], ids
print('TOTAL 0 FAIL concurrency lock + two parallel dry tasks isolated')
