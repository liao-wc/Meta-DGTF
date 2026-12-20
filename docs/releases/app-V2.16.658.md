# App V2.16.658

## 修复：统一 SA 首页刚渲染的回复被普通任务轮询切回首屏（stage-empty）

### 发现

`super_agent_browser_check.py` 的 `header.visible` 一直红，且截图显示发送「你好」后页面
停在欢迎页；但 `#runlog-body` 的 `textContent` 里有完整回复、`.sa-home-turn` 也在 DOM 里。
用 `_diag_sa_home_stage.py` 给 `DOMTokenList` 打桩抓调用栈，定位到：

- `renderTasks()` 只守了 `dgtfAgentViewActive`，没守统一首页的 `window.__saUnifiedActive`；
- SA 快速问答/统一会话渲染在 `#runlog-body`，`taskData` 里没有对应普通任务，
  `renderTasks()` 走到 `!ids.length && !arch` 分支 ⇒ `#runlog.classList.add('hidden')` +
  `remove stage-run / add stage-empty`；
- 只要 `pollLanes`/`loadExistingTasks` 等任一路径调用 `renderTasks()`，刚渲染的会话
  就被盖成欢迎页（DOM 还在但 `display:none`）。这既是浏览器回归失败的原因，也是真实
  UI 缺陷：用户发完消息后可能看到页面弹回首屏。

### 修复

- `dgtf_app/static/app.js::renderTasks()`：开头增加 `if (window.__saUnifiedActive) return;`，
  统一 SA 首页占用 `#runlog` 时普通任务轮询不覆盖；
- `setDgtfAgentMode(false)`（退出 SA 回普通模式）：清掉 `window.__saUnifiedActive = false`，
  避免上面的守卫把普通模式的任务日志永久跳过；
- 缓存串 `2.16.657-v2-mode` → `2.16.658-unified-guard`。

### 验证

- `super_agent_browser_check.py` 单轮/两轮：`turn1.output`、`header.visible`（`#runlog` 真实
  有宽高且非 hidden）、`ext.status.visible`、`turn2.preserved`、`turn2.no_waiting` 全绿；
- `fast_gate`、`selftest`、`eval_harness` 见提交记录与证据刷新。

### 影响面 / 回滚

- 只影响前端 `renderTasks` 的守卫与 SA→普通模式切换时的标记清理；回滚需还原两处并回退版本。
