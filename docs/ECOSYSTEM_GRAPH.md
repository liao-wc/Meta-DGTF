# 生态链路图

生成：2026-12-02T23:56:35

- 平衡分：65/100（degraded）
- 节点：14/16 ok
- pending：0

| 节点 | 状态 | 详情 |
|---|---|---|
| app | ok |  |
| autonomy | ok | {'pending': 0} |
| guard | degraded | {'project_ok': False, 'anomalies': ['app_restart_hot', 'evidence_failed', 'evidence_stale', 'evidenc |
| local_llm_05 | ok |  |
| shim | ok |  |
| llama35b | ok |  |
| model4b | ok |  |
| bge | ok |  |
| lodedb | ok |  |
| dsh | off | HTTPError: HTTP Error 401: Unauthorized |
| memory | ok | {'facts_bytes': 1094} |
| delivery | ok | {'packages': 22} |
| tech_radar | ok | {'radars': 3} |
| research | ok | {'reports': 1} |
| traces | ok | {'events': 73} |
| research_notes | ok | {'notes': 8} |

## 链路

- app → autonomy（executes）
- autonomy → guard（guarded_by）
- autonomy → local_llm_05（local_inference）
- app → shim（openai_compat）
- shim → local_llm_05（upstream）
- autonomy → llama35b（hybrid）
- autonomy → model4b（hybrid）
- shim → bge（retrieval）
- autonomy → memory（context）
- memory → research（evidence）
- delivery → tech_radar（informed_by）
- tech_radar → research（backed_by）
- guard → delivery（quality_gate）
- app → dsh（mcp_dsh_runtime）
