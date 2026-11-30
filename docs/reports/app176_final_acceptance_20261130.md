# App 176 + 本地优先后完整验收（2026-11-30）

## 结果
```text
MCP 验收套件：ok=true（18/18）
  external_client 24 / app_sa 38 / app_desktop 28
  desktop_chain/uia/office/record 全 ok
  closed_loop / mutual_supervision / desktop_context / evolution 全 ok
  cloud_arm ok（direct 59 / planner 1255）
  browser_internet ok
  desktop_parallel ok（3/6/30）
  hybrid_shared_task ok（det/cloud match，604 tokens）
  hybrid_file ok（det/cloud match）
  cleanup ok / shared_mcp ok

App 自检：618 PASS / 0 FAIL
```

## 本地优先
```text
DGTF_BUDGET_MODE=local_first
DGTF_LOCAL_BONUS=2.0
plan：engine → mission → remote → dsh → ...
普通问题“为什么本地优先能省钱”190ms 本地概念回答
```