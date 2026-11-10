# App 2.4.90（2026-11-10，PATCH · V2主链统计）

## 主题

独立 V2 主链运行统计。

## 改动

- GET /api/agent/v2main/stats
- App「V2统计」显示 total/done/error/avg_chars/repairs/fallbacks/modes
- 只读 runs/v2main/*.json

## 验证

- stats API PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除按钮/路由；缓存串回退 2.4.89。
