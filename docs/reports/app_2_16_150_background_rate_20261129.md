# App 2.16.150 后台执行比例（2026-11-29）

## UI 实测
```text
真实无头 Edge：#dgtf-agent-overview
  contains_playbook=true
  contains_background=true
  App 2.16.150
  “操作预检：319 · 拒绝 1（0%）· 常用规则 desktop_run · 后台 88%”
  双向监督：Agent ok · 后端签名 ok · agent age 110s
```

## 意义
```text
后台优先率可见；
当前 88% 的操作走 UIA/context/CMD/Office 等后台路径；
不是靠截屏堆出来的成功率。
```