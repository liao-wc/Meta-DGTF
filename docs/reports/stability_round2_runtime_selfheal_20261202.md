# 稳定性闭环 — 第2轮：存储自愈、MCP freshness、win32 缓存

## 真实问题

1. health 告警 storage_consistency：
   autopilot 只按快照年龄跳过，不检查 ok=false，一次瞬态失败冻结一小时。
2. 运行中 MCP server 与源码漂移，缺少 fresh/stale 诊断。
3. 全套测试失败：test_self_tooling::test_real_local_tool_exercise。
   win32 practice 把“窗口未找到”的失败结果缓存30分钟。

## 修复

- storage：仅“新鲜且 ok=true”才跳过；失败快照立即重跑。
- MCP sa_status 增加 runtime_freshness：boot_ts/source_mtime/stale/hint。
- win32 practice：仅成功结果缓存；失败立即重试，窗口枚举加一次重试。
- 测试：MCP UTF-8、MCP freshness、self_tooling 均通过。

## 验证

- health warnings=[]，App 2.16.297。
- storage_consistency_latest.json ok=true。
- 失败用例：3 passed。
- 最终全套：890 passed / 1 skipped / 0 failed（357s）。
- 能力矩阵：12/12 = 1.000。
- 余额 ¥11.23。

## 待处理

- 运行中的旧 MCP server 进程仍无 runtime_freshness/UTF-8 新代码；
  下次 DSH 重启后生效（子进程协议测试已覆盖）。