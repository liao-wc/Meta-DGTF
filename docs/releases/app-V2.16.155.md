# Meta-DGTF App V2.16.155

## 改进（SA 自迭代）

- 侧边栏 Agent 灯优先读 Super Agent 守护线程，DSH 只作补位；
- 七灯改为读取综合状态：`/api/status/sidebar` + `/api/health` + `/api/agent/self_check`；
- 新增 ok / warn / no 三态灯；
- 本地 LLM 读取增加 15s 缓存与 health/self 快照；
- selftest 新增：Agent 优先 SA 守护、七灯综合状态 两项检查。

## 说明
```text
内容来自 SA 并行自迭代，经审查为纯前端状态展示改进，不改后端接口语义。
```