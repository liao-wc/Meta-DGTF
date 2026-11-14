# App V2.11.204 发布说明

日期：2026-11-14
主题：团队复杂任务补足子会话、outbox 部分成功、监督器 ping 自愈

## 修复

1. 团队复杂任务扇出
   - 复杂/角度任务如果空闲子会话不足，按 fanout 动态创建补足；
   - 修复“并行任务只派 1 个子会话”的问题。

2. outbox 部分成功
   - 外部通道（飞书/GitHub）失败不再阻断 file 通道成功；
   - 返回 partial 与 errors，但 durable file 投递成功即标记 sent；
   - 清理测试遗留飞书 webhook 配置，仅保留 file 通道。

3. App 监督器
   - 健康探测改用 /api/ping（快速）；
   - 端口开放但 ping 连续 6 次失败时，kill hung App，下一轮重启；
   - 健康后重置 busy_ticks。

4. team 验收
   - 任务加入“并行处理”，避免“只回复”被判定为 trivial；
   - 实测 children_done=3，真实写入 probe 成功。

## 验证

runtime                  PASS
outbox_preflight         PASS
local_run                PASS
team                     PASS（children_done=3，fallback=null）
team_aggregation         PASS（children_done=3，三角度覆盖，sources=3）

上一轮全量失败项 5 项现已全部专项通过；全量 33 套仍需最终复跑。

版本号 2.11.203 → 2.11.204，缓存标记 2.11.204-team-fanout-outbox。
