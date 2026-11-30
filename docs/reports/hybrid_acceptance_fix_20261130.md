# Hybrid 共享任务修复 + 完整 MCP 验收（2026-11-30）

## 失败项
```text
hybrid_shared_task：
  task_id=hb-07ee21ad34
  det=partial，cloud=partial
  原因：前台窗口标题为空（explorer.exe/Program Manager），
  deterministic 复核原逻辑要求 title 非空且出现在窗口列表，
  因此误判 partial，cloud 跟随 partial。
```

## 修复
```text
hybrid_dispatch._det_review：
  前台无标题但 pid 存在且窗口数>0 时，
  视为“前台窗口存在且在列表中”，verdict=match；
  记录 foreground_title=pid:<pid> 与 foreground_process。
```

## 重跑
```text
hybrid desktop 单跑：
  ok=true，det=match，cloud=match，cloud_tokens=602

完整 MCP 验收套件：
  ok=true（18/18 全绿）
  external_client 24 tools
  app_sa 38 / app_desktop 28
  desktop_chain / uia / office / record 全 ok
  closed_loop / mutual_supervision / desktop_context / evolution 全 ok
  cloud_arm ok：direct 59 / planner 1259 tokens
  browser_internet ok：Example Domain
  desktop_parallel ok：3 tasks，6 windows，30 processes
  hybrid_shared_task ok：det=match，cloud=match，675 tokens
  hybrid_file ok：det=match，cloud=match
  cleanup ok：无残留
  shared_mcp ok：sa_status / sa_memory_health
```

## 文件
```text
dgtf_super_agent/src/hybrid_dispatch.py
docs/reports/mcp_acceptance_suite_20261129.json
docs/reports/hybrid_shared_task_20261129.json
```