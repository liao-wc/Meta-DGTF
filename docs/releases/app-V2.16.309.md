# Meta-DGTF App V2.16.309

## 纯对话跳过 DSH 建会话

- 纯对话直连不再提前创建 DSH 会话（冷启动约20s）。
- 直连失败才在 worker 内解析/创建 DSH，再升级执行。
