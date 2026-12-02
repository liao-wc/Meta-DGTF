# AGI 生态闭环 · 第 29 轮：自发布治理完善

## 1) 回滚二次确认

- 面板：confirm 对话框；
- 后端：必须 `confirm=yes`；
- 实测无确认返回 400 confirm_required，且不写请求。

## 2) 快照列表

- `/api/sa/autonomy/self_release_snapshots`；
- 面板“快照列表”；
- 显示 snapshot / version / files；
- 实测 5 个快照。

## 3) 自发布失败通知

- guard 写 dgtf_memory/autonomy/notifications.jsonl；
- success/failed 都留通知；
- dashboard 暴露 release_notifications。

## 4) 自发布纳入审计面板

- dashboard 新增 self_release（state/heartbeat/snapshots）；
- policy 新增 allow_self_release / self_release_cooldown_s。

## 实机

```text
2.16.406 → 2.16.407
APP 2.16.407
warnings=[]
pending=0
PAGE_CONFIRM True
SNAPS 5
DASH_SELF True
REL success 2.16.407
```

## 测试

```text
20 passed
```