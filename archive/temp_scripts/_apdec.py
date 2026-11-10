import sys
sys.path.insert(0,'dgtf_app')
import server
for cat,prio,plan in [('agent_runtime','P1','修改 dgtf_v2/agent_bridge.py，运行 fast_gate.py 验证'),('fact_correctness','P0','修改 元DGTF-V1.30.0.py 验证 fast_gate'),('quality_signal','P2',''),('docs','P2','更新 docs/README.md，检查格式')]:
 p={'status':'pending','plan':plan,'triage':{'category':cat,'priority':prio}}
 print(cat,prio,server._autopilot_decision(p))
