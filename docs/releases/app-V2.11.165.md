# App V2.11.165 发布说明

日期：2026-11-14
主题：coordinator / session_permissions 高负载缓存

## 问题

UI 契约在高负载下连续出现读超时：

/api/super_agent/coordinator
/api/super_agent/session_permissions

原因是两者同步查询 DSH，DSH 忙时阻塞请求线程。

## 修复

- coordinator 状态改为后台刷新缓存：
  - 首请求立即返回 warming；
  - 后台线程计算真实快照；
  - 后续请求毫秒级返回；
- session_permissions 同样处理；
- 启动时预热 health / coordinator / session_permissions。

## 验证

coordinator 连续请求：

首次 3.73s
后续 0.02s / 0.03s

UI 契约：

coordinator = PASS
session_permissions = PASS

仍存在：

/api/super_agent/health
/api/super_agent/unified/status

在 DSH 忙时读超时，下一轮继续缓存化。

版本号 2.11.164 → 2.11.165，缓存标记 2.11.165-state-cache。
