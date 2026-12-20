# App V2.16.659

## 修复：临时测试 server 不再覆盖主实例的 `.access_token`

### 发现

跑 SA 专项检查时 `super_agent_source_check` 突然 `RemoteDisconnected`，排查中注意到
`dgtf_memory/.access_token` 的主实例口令（64 位）变成了 `selftest_15784` —— 这是
`scripts/app_selftest_gate.py` 起的临时 server 的口令。根因：

- `dgtf_app/server.py` 启动时无条件把本次 `token` 写进共享的
  `dgtf_memory/.access_token`（注释原意是「显式 --token / 环境变量 / 随机生成都写」）；
- 但自检门、启动预算检查等临时 server 都用空闲端口 + `--token selftest_*`，
  也会覆盖这个文件；
- 主 App 的 `_effective_token()` 每次动态读该文件 ⇒ 正在运行的 8765 实例口令被悄悄
  轮换，旧书签/旧脚本 401，且临时 server 退出后也不会还原（脚本承诺「绝不碰用户正在用
  的 8765 实例」）。

### 修复

- `dgtf_app/server.py::main()`：只有主实例（`--port 8765`，默认端口）才写
  `.access_token`；临时 server（空闲端口）不写盘，仍使用传入的 `--token`；
  `start_app.ps1`（端口 8765 + `DGTF_ACCESS_TOKEN` 环境变量）行为不变；
- `scripts/app_selftest_gate.py`：新增判据 `token_file_preserved` —— 启动临时 server
  前后对比 `.access_token` 字节，不一致直接判 FAIL（并写进证据 JSON）。

### 同批脚本修复（不影响 App 版本）

- `scripts/super_agent_cadf_blind_ui_check.py`：2.11.263 起盲评 UI 卡片已按设计删除
  （旧数据集 28/30 是两侧答案相同的废题，接口留给外部脚本），旧脚本还在找已删除的
  DOM，永远超时失败并拖慢 SA 全套检查。改为 API-only 契约检查：
  `blind/next` 出题且只出有效题（两侧答案不同）、`blind/vote` 记票 +1、回滚本次
  自动化测试票后统计复原。

### 验证

- 重启后 `super_agent_source_check` 连续两次 rc=0（webhook → fast_local run，
  mandate 正确绑定 source=webhook/actor=tester）；
- `super_agent_cadf_blind_ui_check` 4/4 通过，投票后 votes 0→1 并回滚回 0；
- `app_selftest_gate` 复跑：selftest 627/0 且 `token_file_preserved=true`；
- `fast_gate` 61/61、`eval_harness` 10/10。

### 影响面 / 回滚

- 只影响启动时口令文件的写盘条件与相关检查脚本；回滚需还原 server.py 的一处条件并
  回退版本。
