# 生态链路图

生成：2026-12-20T22:49:07

- 平衡分：65/100（degraded）
- 节点：12/14 ok（retired 2）
- pending：0

| 节点 | 状态 | 详情 |
|---|---|---|
| app | ok |  |
| autonomy | ok | {'pending': 0} |
| guard | degraded | {'project_ok': True, 'anomalies': ['app_health_degraded', 'evidence_stale', 'evidence_stale', 'evide |
| local_llm_05 | retired | legacy 0.5B/shim retired (hybrid mode) |
| shim | retired | legacy 0.5B/shim retired (hybrid mode) |
| llama35b | ok |  |
| model4b | ok |  |
| bge | ok |  |
| lodedb | ok |  |
| dsh | off | URLError: <urlopen error timed out> |
| memory | ok | {'facts_bytes': 1094} |
| delivery | ok | {'packages': 22} |
| tech_radar | ok | {'radars': 3} |
| research | ok | {'reports': 1} |
| traces | ok | {'events': 2901} |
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
