# Meta-DGTF App V2.16.166

## 回退

- 撤回普通模式（normal task）上的 UI 快答短路：
  普通模式恢复原有 DGTF 任务链，不再被简单问题改写。
- 撤回 auto 的简单问候/状态 → daosheng_fast 特判：
  auto 恢复原语义（统一道生模式）。

## 保留
```text
SA/后端相关改进保留：
  /api/quick/answer 云臂优先（接口仍在，供 SA 专属使用）；
  DSH 端口自愈；
  共享 MCP 验收等。
```

## 说明
```text
用户明确要求“优先做 SA 相关的，别动普通模式”，
因此普通模式行为回退到改动前。
```