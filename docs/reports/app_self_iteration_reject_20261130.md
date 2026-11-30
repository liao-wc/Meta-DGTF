# App 自迭代拒绝路径（Round 141，2026-11-30）

## 实测
```text
propose：ok=true，status=pending_approval
decide(approve=false)：ok=true，status=rejected
decided_by=teacher-app-e2e
文件不存在=False
主仓 HEAD 未变：ec8f68002594…
```

## 结论
```text
拒绝路径会丢弃 worktree，不污染主仓；
App 自迭代 propose/approve/reject/rollback 四条路径均闭环。
普通模式未动。
```

## 当前
```text
App：2.16.175
warnings：[]
```