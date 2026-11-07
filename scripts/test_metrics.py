# -*- coding: utf-8 -*-
import os,sys,tempfile
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
os.environ['DGTF_METRICS_PATH']=str(Path(tempfile.mkdtemp())/'metrics.json')
from dgtf_v2.metrics import record,snapshot
record('timestamp',provider='rfc3161',status='rfc3161_verified',trusted=True,duration_ms=12)
d=snapshot(); assert d['metrics']['timestamp']['count']==1 and d['metrics']['timestamp']['avg_ms']==12, d
print('TOTAL 0 FAIL metrics: counters/last/avg persisted')