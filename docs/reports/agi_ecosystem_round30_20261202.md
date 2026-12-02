# AGI 生态闭环 · 第 30 轮：自发布可视化与策略

## 1) 快照差异

- `快照差异` / `/api/sa/autonomy/self_release_diff`；
- 对比 server.py/README/CHANGELOG/version；
- 输出 added/removed/modified；
- 实测 4 个文件变化。

## 2) 发布历史

- `发布历史` / `/api/sa/autonomy/self_release_history`；
- 读取 receipts + state；
- 实测 4 条。

## 3) 通知直达回滚

- dashboard release_notifications；
- 面板显示通知；
- 带 snapshot 的通知可点击回滚（confirm + confirm=yes）。

## 4) 自发布策略

- `self_release_mode=auto/approval/disabled`；
- guard 执行前读取策略；
- 本机当前 auto。

## 5) 自发布 2.16.408

```text
APP 2.16.408
warnings=[]
pending=0
PAGE relDiff/relHistory/relRollbackSnap True
DIFF ok 4 changes
HIST ok 4 rows
REL success 2.16.408
```

## 测试

```text
21 passed
```