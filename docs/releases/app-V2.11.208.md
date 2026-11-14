# App V2.11.208 发布说明

日期：2026-11-14
主题：团队派发补记四闭环验收标记（four_party 修复）

## 改动

- `dgtf_app/server.py` 新增 `_mark_four_loop_acceptance()`：app-queue 团队派发成功后，把 `acceptance.four_party=true` 写入 `dgtf_memory/closed_loop/latest.json`；
- 原因：统一状态的 `four_loop.four_party` 读自该文件的 acceptance，而 app-queue 派发不经过 `closed_loop.run()`，导致始终为 false；
- 版本 2.11.207 → 2.11.208，缓存串 `2.11.208-a`。

## 验证

- 2.11.206/207 实测：team `done`、输出含“统一团队验收通过”且收到 3 路子会话答案，但 `four_party=false`；
- 本改动在派发成功后登记标记，预期 `four_party=true`。
