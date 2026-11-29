# Meta-DGTF App V2.16.162

## 修复

- DSH health 新增 `rpc_busy` 状态后，自检允许列表未同步；
- selftest 的 state 允许集合加入 `rpc_busy`。

## 背景
```text
完整验收在 app_selftest 报：
  /api/dsh/health 真实入口有 state 产出 FAIL
实际返回 state=ok 或 rpc_busy，属语义扩展，不是端点坏。
```