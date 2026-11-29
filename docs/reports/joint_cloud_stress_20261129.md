# 云端就绪后的联合压测（2026-11-29）

## 8 分钟联合压测（soak + MCP 20 + 套件并行）

```text
samples：20
errors：2
failed_delta：0
max_active：1
audit：ok，7430 行，broken=[]
storage_ok：true

失败原因：并发 20 连击下 App /api 采样偶发超时；
审计链与存储仍完整。
```

## 单独复跑（干净队列）

```text
5 分钟 soak：samples 15，errors 0，failed_delta 0
MCP 20 连击：脚本检查时 19/20 done，最后 1 个在脚本退出后完成；
最终 goals.json 状态：20/20 done
```

## 结论
```text
云端 Key 就绪后，本地/MCP/云路径均可用；
极限并发下 App 报告接口有瞬时超时，但审计与存储一致；
干净队列下 soak 与 MCP 连击无错误。
```

## 证据

docs/reports/self_soak_20261129_1408.json
docs/reports/self_soak_20261129_1425.json
docs/reports/mcp_throughput_20_20261129.json