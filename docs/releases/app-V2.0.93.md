# App V2.0.93 发布说明

发布日期：2026-11-01

上一版：App 2.0.92

## 主题

优化标准/演练模式从输入框发送的延迟。

## 根因

- build_plan 的语义缓存预判在 embedding 服务不可用时仍会读候选并等连接（实测 mock POST 2.1–2.3s）。
- 标准模式本地模型 route 预判最多耗 1.5s，阻塞创建任务响应。

## 修复

- mock 任务跳过语义缓存预判。
- embedding 服务 150ms 快速探测 + 30s 缓存；不可用直接跳过候选扫描与 embedding。
- 本地 route 预判预算限制为 0.45s，超时立即规则回退。
- 实测 build_plan：mock 2.29s → 0.26s；standard 1.90s → 0.91s。

## 验证

- App 全方位检查
- App 版本一致性
- App selftest
- fast_gate

## 静态缓存

2.0.93-sendfast
