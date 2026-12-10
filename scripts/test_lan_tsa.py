# -*- coding: utf-8 -*-
import json,subprocess,sys,time,urllib.request
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from dgtf_v2.timestamp_anchor import anchor,verify
port=8799
p=subprocess.Popen([sys.executable,str(ROOT/'scripts/tsa_lan_server.py'),'--port',str(port)],cwd=str(ROOT),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
try:
    for _ in range(30):
        try:
            urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health',timeout=1); break
        except Exception: time.sleep(0.3)
    else: raise SystemExit('TSA not ready')
    import urllib.error
    bad=urllib.request.Request(f'http://127.0.0.1:{port}/api/timestamp',data=b'{"hash":"abc123"}',method='POST',headers={'Content-Type':'application/json'})
    try:
        urllib.request.urlopen(bad,timeout=5)
        raise SystemExit('unauthorized timestamp accepted')
    except urllib.error.HTTPError as e:
        assert e.code==403, e.code
    a=anchor('abc123',provider='lan',tsa_url=f'http://127.0.0.1:{port}')
    assert a['status']=='lan_verified' and a['trusted'] is True and a.get('trust_scope')=='lan', a
    assert verify('abc123',a)['ok'] is True, a
    assert verify('other',a)['ok'] is False
    print('TOTAL 0 FAIL LAN TSA: auth required, token issued, hash verified, tamper rejected, trust_scope=lan')
finally:
    p.terminate()
    try: p.wait(timeout=5)
    except Exception: p.kill()