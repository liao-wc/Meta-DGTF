# Meta-DGTF App V2.16.303

## 对话直连延迟优化

- remote 成功立即返回，不再等待本地备份 worker 退出。
- 本地 worker 后台继续，只在 remote 失败时作为兜底。
