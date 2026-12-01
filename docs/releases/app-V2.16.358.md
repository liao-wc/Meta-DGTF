# Meta-DGTF App V2.16.358

## 直连问答短 TTL 缓存

- 相同问题（规范化后）10 分钟内复用答案。
- 仅缓存纯对话成功结果；工具任务不缓存。
- backend=cache，workers=cache，秒回。
