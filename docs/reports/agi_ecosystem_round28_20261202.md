# AGI 生态闭环 · 第 28 轮：自发布面板 + 回滚

## 新增

- `/autonomy` 自发布表单：
  - 版本/原因；
  - 排队发布；
  - 刷新状态；
  - 回滚上一版本；
- 后端：
  - /api/sa/autonomy/self_release_request；
  - /api/sa/autonomy/self_release_status；
  - /api/sa/autonomy/self_release_rollback；
- guard 新增 action=rollback：快照恢复→重启→健康验证→审计；
- 本地任务：回滚自发布 / 回滚上一版本。

## 实机

```text
2.16.405 → 2.16.406
self-release guard 成功
APP 2.16.406
warnings=[]
pending=0
PAGE relReq=True self_release_rollback=True
RELSTATUS success 2.16.406
```

## 测试

```text
19 passed
```