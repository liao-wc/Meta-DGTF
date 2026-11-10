# App 2.4.80（2026-11-10，PATCH · 生产产物适配）

## 主题

最新真实生产 packed 产物适配为统一 V2 状态。

## 改动

- dgtf_v2/production_adapter.py
- GET /api/agent/fullchain/production/latest
- App「生产适配」显示来源/问题/层/答案预览
- 结果落盘 production-*.unified.json

## 验证

- adapter tests 1 PASS
- production API PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除按钮/适配器；缓存串回退 2.4.79。
