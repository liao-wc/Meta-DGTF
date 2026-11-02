# App V2.1.06 发布说明（2026-11-02）

> 类型：PATCH（预算档可见 + 低预算默认链路实测）。引擎 V2.2.124 不变。

## 1. 路由读数新增预算档

- `/api/router/status` 返回 `budget_tier`：quality / fast_degraded（<¥5）/ local_first（<¥2）/ local_last（<¥0.5）；
- 读数台「动态后端路由」卡片显示当前预算档，低余额降级路径可审计。

## 2. 低预算默认链路实测（真实 App 任务）

- 余额 ¥1.77、题：成年人正常心率是多少次每分钟？；
- plan：tier=fast、web=on、rounds 0:1,1:2,both:1,all:1、backend=cloud；
- 实跑：wall **190s**、tokens **439,109**、cap **0.4505**、coverage 0.7524、verified=false；
- 说明低预算默认链路能自动降 fast + 联网并完成任务，但实际 tokens 明显高于预算估算（估 50k），
  预算估算对 fast+web 任务偏乐观，后续需校准。

## 3. 默认 probe（V2.2.124 复跑）

- 82/82 PASS；442 calls / 1670.8s（GPU 争用环境）；case0 not_achieved 1.0、case1 blocked、both blocked、all not_achieved 0.75；
- 质量结果波动明显，不宣称稳定达成；证据矩阵保持“不稳定/不宣称”。
