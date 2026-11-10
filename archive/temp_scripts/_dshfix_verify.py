import sys,json
sys.path.insert(0,'.')
import dgtf_app.server as S
print('MODULE_RUNNER',S.runner.__name__)
res=S._auto_engine_run(mock=True,question='DSH修复验证：全流程运行态共享',timeout=180)
print('RES',json.dumps(res,ensure_ascii=False))
tid=res.get('task_id')
print('SHARED_TASK',bool(S.runner.get_task(tid)),'TASK_KEYS',list((S.runner.get_task(tid) or {}).keys())[:8])
