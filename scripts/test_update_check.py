# -*- coding: utf-8 -*-
import base64,hashlib,http.server,json,os,socketserver,sys,tempfile,threading
from pathlib import Path
ROOT=Path('.').resolve(); sys.path.insert(0,str(ROOT/'dgtf_engine'))
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization
td=Path(tempfile.mkdtemp()); data=b'update-binary'
(td/'update.bin').write_bytes(data)
priv=Ed25519PrivateKey.generate(); pub=priv.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)
port=8802
man={'version':'9.9.9','url':f'http://127.0.0.1:{port}/update.bin','sha256':hashlib.sha256(data).hexdigest(),'notes':'test'}
raw=json.dumps(man,sort_keys=True,ensure_ascii=False).encode(); man['signature']=base64.b64encode(priv.sign(raw)).decode()
(td/'manifest.json').write_text(json.dumps(man),encoding='utf-8')
class H(http.server.SimpleHTTPRequestHandler):
    def __init__(self,*a,**k): super().__init__(*a,directory=str(td),**k)
    def log_message(self,*a): pass
srv=socketserver.TCPServer(('127.0.0.1',port),H); threading.Thread(target=srv.serve_forever,daemon=True).start()
cfg=td/'update_config.json'; cfg.write_text(json.dumps({'manifest_url':f'http://127.0.0.1:{port}/manifest.json','public_key':base64.b64encode(pub).decode()}),encoding='utf-8')
os.environ['DGTF_UPDATE_CONFIG']=str(cfg)
from dgtf_v2.update_check import check,download,verify_manifest
try:
    c=check(); assert c['ok'] and c['available'] and c['verified'], c
    d=download(c['manifest'],out_dir=td/'dl'); assert d['ok'] and Path(d['path']).read_bytes()==data, d
    bad=dict(c['manifest']); bad['version']='1.0.0'
    assert verify_manifest(bad,base64.b64encode(pub).decode()) is False
    print('TOTAL 0 FAIL remote update: signed manifest + hash download + tamper reject')
finally:
    srv.shutdown(); srv.server_close()