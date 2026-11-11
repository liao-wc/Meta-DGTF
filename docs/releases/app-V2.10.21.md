# App 2.10.21

日期：2026-11-11
类型：PATCH

## 主题

DSH 当前会话失败自动回落统一内核。

## 改动

- dsh_current 后端在 DSH 异常、超时或 MALFORMED_RESPONSE 时自动切回 dgtf_super_agent。
- 失败不中断整轮任务；前端继续收到统一内核事件。
- 保留 2.10.20 的自主调度、DSH 后端和错误重试。

## 验证

- App 全量检查 PASS
- App 版本一致性 PASS
