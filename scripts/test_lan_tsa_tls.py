# -*- coding: utf-8 -*-
import subprocess,sys,time,urllib.request,ssl
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
port=8803
p=subprocess.Popen([sys.executable,str(ROOT/'scripts/tsa_lan_server.py'),'--port',str(port),'--tls'],cwd=str(ROOT),stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
try:
    for _ in range(40):
        try:
            ctx=ssl._create_unverified_context(); urllib.request.urlopen(f'https://127.0.0.1:{port}/api/health',timeout=1,context=ctx); break
        except Exception: time.sleep(0.3)
    else: raise SystemExit('TLS TSA not ready')
    from dgtf_v2.timestamp_anchor import anchor,verify
    a=anchor('tls-e2e',provider='lan',tsa_url=f'https://127.0.0.1:{port}')
    assert a.get('status')=='lan_verified' and verify('tls-e2e',a).get('ok') is True, a
    print('TOTAL 0 FAIL LAN TSA TLS: https + self-signed cert verify + auth token')
finally:
    p.terminate()
    try: p.wait(timeout=5)
    except Exception: p.kill()