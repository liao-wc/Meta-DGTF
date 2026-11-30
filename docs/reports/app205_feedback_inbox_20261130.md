# SA守护文案与反馈箱统一（App 2.16.205）

## 周期澄清

- SA守护自检（Autopilot）：默认 120 秒本地自检。
- DSH 深度巡检：dsh_guard.json interval=43200 秒=720 分钟。
- 二者名字与日志文案已分开，不再都叫“巡检”。

## 反馈统一

- SA 守护自检 / DSH 深度巡检派发、完成、失败、回执超时。
- 自我迭代 propose/decide/merge/reject/merge_failed。
- 自检 cycle、Mission 结果、学习、反馈。
- 全部调用 self_messages.push_sa，进入“SA 发给我的消息”框。

## UI

- 按钮：SA守护自检：开/关
- 提示：本地 120 秒自检 + DSH 深度巡检 720 分钟。
- 开启守护不再创建/占用当前 DSH 对话。

## 测试

- test_feedback_inbox.py + test_xiaosa_module.py：6 passed
