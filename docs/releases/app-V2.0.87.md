# App V2.0.87 发布说明

发布日期：2026-11-01

上一版：App 2.0.86

## 主题

长跑默认不限超时。

## 改动

- DGTF_TASK_TIMEOUT_S 默认 0：无总墙钟硬截断。
- DGTF_TASK_STALL_S 默认 0：不再因日志暂停自动终止。
- 只有显式设置环境变量才启用限制。
- 归档仍记录 timeout/stalled/cancelled。

## 验证

- App 全方位检查
- App 版本一致性
- App selftest
- fast_gate

## 静态缓存

`2.0.87-unlimited`
