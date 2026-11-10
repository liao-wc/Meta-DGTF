# App 2.4.69（2026-11-10，PATCH · 全链路健康）

## 主题

全链路状态增加健康评分、等级、告警。

## 改动

- /api/agent/fullchain 增加 health：score/grade/alerts
- 权重：App20 + Agent20 + V2引擎30 + 修复成功率30
- 告警：app_down / agent_down / v2_engine_down / repair_success_low / repair_failed_runs
- App「全链路」显示健康。

## 验证

- fullchain health PASS
- App 版本一致性 PASS
- Super Agent E2E 8/8 PASS

## 回滚

- 移除 health；缓存串回退 2.4.68。
