# App 2.4.96（2026-11-10，PATCH · V2 lane 重试）

## 主题

独立 V2 主链 lane 失败自动重试一次。

## 改动

- max_lane_retries=1
- 失败 lane 重试并记录 layer_retry
- Agent 116 PASS

## 验证

- lane retry PASS
- App 版本一致性 PASS
- E2E 8/8 PASS
