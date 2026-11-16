# App V2.11.276 发布说明

日期：2026-11-16
主题：调度可观测可控 + 修网页回复假成功

## 界面变化

配置面板「后端与模型」新增独立的**调度后端**下拉：

```
auto / deepseek_web / planned_actions / workbuddy_chat / workbuddy_tools
dsh / remote / actions / dry
```

它只影响主输入框的 Super Agent 模式，与旧的 `dgtf-agent-backend`
（统一路由内核 / 当前 DSH 会话）语义不同，所以没有复用那个控件。
选了具体后端就只跑它一个，不偷偷降级；留空为自动调度。

结果区现在显示实际使用的后端和降级链，例如：

```
后端：deepseek_web
已提交 · done · 降级链：dsh✗→deepseek_web✓
```

## 修了一个假成功

`DeepSeekWebBackend._extract()` 原本在整个 DOM 快照上 `rfind(发送文本)`。
但模型还没回复时，输入框的 `value` 属性已经写入了发送文本——于是会命中
`<textarea value="…">` 并把后面的属性片段当成答案返回，表现为"秒回且成功"。

现在先过滤掉 `<textarea>` 行，只从消息 div 提取；没有消息气泡时返回空、
继续轮询。判据覆盖两种情况：有气泡时取正确答案，只有 textarea 时必须为空。

## 已知边界

- 网页版在**超长会话**下 DOM 快照会截断历史，回复可能读不到（45s 后明确失败并降级）；
  这不是提取 bug，是页面可见 DOM 的限制；
- `planned_actions` 仍默认关闭，需 `allow_planning=true`；
- WorkBuddy CLI 仍待用户登录。

## 判据

- SA 套件 205/205；UI 验收 7/7；`fast_gate` 32/0。
