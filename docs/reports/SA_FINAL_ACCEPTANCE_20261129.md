# Meta-DGTF / SA 实机验收总文档（2026-11-29）

## 1. 结论

```text
App 2.16.145 在本机实机运行；
SA 已能接管本地电脑、通过 MCP 接管应用、通过互联网与外部连接，
并保留真实的 DNT / 审计 / 记忆 / 混合成本证据。
```

## 2. 版本与门禁

```text
App：2.16.145
Engine：Meta-DGTF-V2.4.5.py
FastGate：42 / 42 PASS
App Perf Budget：18 / 0 PASS
```

## 3. 测试

```text
pytest dgtf_super_agent/tests -q
→ 785 passed, 1 skipped, 32 subtests passed

Backend resilience：73 / 0
MCP acceptance suite：4 / 4
```

## 4. 本地电脑接管

```text
桌面 MCP：15 工具
覆盖：Notepad / 计算器 / 资源管理器 / Edge / PowerShell / IDLE
实机链路：
  终端写文件 → MCP open_path → Notepad 打开
  → 聚焦/截屏/OCR 读到 MCP_CHAIN_SCRIPT_OK_20261129
```

## 5. MCP 接管应用

```text
外部 MCP 客户端：11 工具（独立进程、无 SA import）
App /api/agent/mcp/test：
  SA MCP Server：27 工具
  桌面 MCP Server：15 工具
App 内 SA 原生 mcp_call：
  真实窗口列表 / 桌面命令 / 互联网调用均可
```

## 6. 互联网外部连接

```text
直连 HTTPS：200
App SA → MCP → curl.exe -I example.com：HTTP/1.1 200 OK
互联网场景：
  搜索：返回 5 条真实证据
  API：httpbin /get 返回 origin/url
  下载：example.com 文件 577 bytes
20 分钟联网稳定性：29 / 29 成功
```

## 7. 自主循环与 DNT

```text
连续 MCP 目标：5/5、20/20 done；
  DNT substantive=true，11 层覆盖 1.0
自主真实项目任务：生成项目清单报告
受控修复闭环：失败 → 补丁 → pytest 通过
混合模式：engine_first / deterministic_first /
  evidence_first / local_first / mcp_first
mcp_first 成本：0 token，约 0.5–0.9s
```

## 8. 并发与长期稳定性

```text
45 分钟 soak：154 samples / 0 errors，audit 2696 行完整
30 分钟 soak：104 samples / 0 errors，audit 3507 行
20 分钟并发 soak：67 samples / 0 errors，audit 4596 行
15 分钟并发 + MCP：47 samples / 0 errors，audit 4770 行
GoalStore 4 进程 ×25：100/100 无丢失
并发执行器 burst 6 run_once：3/3 done，health ok
```

## 9. 关键修复（本轮系列）

```text
审计链并发断链 → 跨进程锁 + repair
记忆 500 条窗口丢经验 → 5000 + 教训索引
GoalStore 丢失更新 → 全写跨进程锁
tick 并行竞态 → 跨进程 tick 互斥
MCP 内层/审批失败被当成功 → 语义修正
reviewer 修复类误判 → 确定性认可
```

## 10. 证据目录

```text
docs/reports/sa_soak45_20261129.md
docs/reports/sa_soak30_mcp_20261129.md
docs/reports/concurrency_soak_20261129.md
docs/reports/concurrency_mcp_soak_20261129.md
docs/reports/mcp_acceptance_suite_20261129.md
docs/reports/app_mcp_internet_acceptance_20261129.md
docs/reports/autonomy_mcp_sequential_20261129.md
docs/reports/goalstore_concurrency_stress_20261129.md
docs/reports/reviewer_repair_fix_20261129.md
docs/reports/regression_latest.json
```

## 11. 边界与诚实声明

```text
- “完全自主、自我意识”不作科学结论；本文只记录可复核的工程证据。
- 云端臂需要真实 API key，离线/无 key 时会回退本地。
- 部分 UI 流程以 API + headless 浏览器验证，不等于全 UI 手工覆盖。
- 失败/拒绝/审批暂停均保留原始记录，不伪造成功率。
```