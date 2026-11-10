# App 2.4.91（2026-11-10，PATCH · V2主链详情）

## 主题

App 查看某次独立 V2 主链运行详情。

## 改动

- GET /api/agent/v2main/detail?id=
- App「V2详情」显示状态/lanes/复核/trace/答案预览
- 只读 runs/v2main/<id>.json

## 验证

- detail API PASS
- App 版本一致性 PASS
- E2E 8/8 PASS

## 回滚

- 移除按钮/路由；缓存串回退 2.4.90。
