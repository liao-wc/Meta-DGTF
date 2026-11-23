# App V2.16.6（2026-11-23）

## 修复：任务失败后无法继续对话
- 失败/终止任务现在提供「继续对话」：输入框立即解锁并聚焦。
- 「换新会话」：清除当前本地会话绑定，开一条新对话继续。
- SA 统一视图运行结束/失败后强制把发送键复位为发送态，输入框恢复可编辑。
- 服务启动时释放遗留的 running/queued 本地会话状态为 interrupted，避免旧会话锁住新消息。

## 实测
- 失败任务 UI：继续按钮可见，点击后焦点回到 #question。
- 页面脚本 saContinueConversation 可调用，输入框聚焦。
- 证据：docs/reports/continue_failed_task_ui_20261123.json
- 证据：docs/reports/continue_conversation_ui_20261123.json

## 说明
- 失败任务本身不自动重跑；产物与失败记录保留。
- 重试 = 原问题新开跑次；继续对话 = 不重试旧任务，直接发新消息。