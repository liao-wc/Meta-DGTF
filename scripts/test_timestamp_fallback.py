# -*- coding: utf-8 -*-
import json,os,subprocess,sys,tempfile,time,urllib.request
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
port=8801
td=Path(tempfile.mkdtemp()); cfg=td/'tsa_config.json'
cfg.write_text(json.dumps({'provider':'rfc3161','tsa_url':'http://127.0.0.1:9/tsr','fallback':{'provider':'lan','tsa_url':f'http://127.0.0.1:{port}'}}),encoding='utf-8')
os.environ['DGTF_TSA_CONFIG']=str(cfg)
p=subprocess.Popen([sys.executable,str(ROOT/'scripts/tsa_lan_server.py'),'--port',str(port)],cwd=str(ROOT),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
try:
    for _ in range(30):
        try:
            urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health',timeout=1); break
        except Exception: time.sleep(0.3)
    else: raise SystemExit('LAN TSA not ready')
    from dgtf_v2.timestamp_anchor import anchor
    a=anchor('fallback-test',provider='rfc3161',tsa_url='http://127.0.0.1:9/tsr')
    assert a.get('status')=='lan_verified' and a.get('trusted') is True, a
    assert a.get('fallback_from')=='rfc3161', a
    print('TOTAL 0 FAIL offline fallback: public TSA failed -> LAN TSA lan_verified')
finally:
    p.terminate()
    try: p.wait(timeout=5)
    except Exception: p.kill()