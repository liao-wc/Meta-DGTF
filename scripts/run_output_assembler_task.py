# -*- coding: utf-8 -*-
"""输出装配器任务自动化入口：状态检查 + M0 可执行。"""
import argparse, json, subprocess, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
MAN=ROOT/'docs/output_assembler_task_manifest.json'
def load(): return json.loads(MAN.read_text(encoding='utf-8'))
def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--status',action='store_true')
    ap.add_argument('--run',default='')
    a=ap.parse_args(); m=load()
    if a.run:
        sid=a.run.lower()
        st=next((x for x in m['stages'] if x['id'].lower()==sid),None)
        if not st: print('unknown stage'); return 2
        if st['id']=='M0':
            r=subprocess.run([sys.executable,'scripts/diagnose_output_loss.py'],cwd=str(ROOT))
            return r.returncode
        print('STAGE %s pending: %s'%(st['id'],st['command']))
        return 3
    print(json.dumps({'schema':'dgtf.output_assembler_status.v1','stages':[
        {'id':x['id'],'status':x['status'],'command':x['command']} for x in m['stages']]},ensure_ascii=False,indent=2))
    return 0
if __name__=='__main__': sys.exit(main())
