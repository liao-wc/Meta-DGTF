# App 2.4.86（2026-11-10，PATCH · V2主链历史）

## 主题

App 查看独立 V2 主链历史运行。

## 改动

- GET /api/agent/v2main/history
- App「V2历史」列出 run_id/status/chars/repairs
- 只读 runs/v2main/*.json
- 仍不依赖 DGTF 生产引擎

## 验证

- history API PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除按钮/路由；缓存串回退 2.4.85。
