import json,time,pathlib
now=time.time()
applied={
 'prop-1792498929253-e60739':('元DGTF-V1.30.0.py',['元DGTF-V1.30.0.py']),
 'prop-1792498929254-940c8d':('Agent 队列来源闸',['dgtf_v2/agent_bridge.py','dgtf_memory/agent_tasks.jsonl']),
 'prop-1792498929255-024a9e':('probe_link 误报闸',['元DGTF-V1.30.0.py']),
}
expired={
 'prop-1792498929235-25c91b':'not_reproducible_current_config',
 'prop-1792593523156-a9183d':'low_priority_quality_signal',
 'prop-1792593523154-cb05cb':'low_priority_quality_signal',
 'prop-1792570081685-e4bff4':'low_priority_quality_signal',
 'prop-1792509394936-60d405':'low_priority_quality_signal',
 'prop-1792509394933-d2f46d':'low_priority_quality_signal',
}
d=pathlib.Path('dgtf_memory/dsh_proposals')
changed=0
for pid,(note,changed_files) in applied.items():
 p=d/(pid+'.json')
 if not p.exists(): print('MISS',pid); continue
 rec=json.loads(p.read_text(encoding='utf-8'))
 rec['status']='applied'; rec['applied_ts']=now; rec['approver']='lead-manual'
 rec['result']={'ok':True,'manual':True,'note':note,
  'repair':{'committed':True,'changed':changed_files,
            'commit':'[main 0282bbf] fix: 修复提案分诊与队列/事实/probe误报','error':''}}
 p.write_text(json.dumps(rec,ensure_ascii=False,indent=1),encoding='utf-8'); changed+=1
for pid,reason in expired.items():
 p=d/(pid+'.json')
 if not p.exists(): print('MISS',pid); continue
 rec=json.loads(p.read_text(encoding='utf-8'))
 rec['status']='expired'; rec['expired_reason']=reason; rec['expired_ts']=now
 p.write_text(json.dumps(rec,ensure_ascii=False,indent=1),encoding='utf-8'); changed+=1
print('CHANGED',changed)
