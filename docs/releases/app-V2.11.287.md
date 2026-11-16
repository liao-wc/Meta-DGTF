# App V2.11.287 发布说明

日期：2026-11-17
主题：完成徽章回首页延迟 / 演练跑完自动回首屏 / 矮屏输入框上移

三处都是**行为与布局修复**，不改配色、字号、间距、组件结构。

## 1. 点「完成」徽章回首页延迟高

**实测根因**：`finishSaConversationHome()` 第一行就 `await api('/api/dsh/app_state/action', {action:'complete'})`。服务端 `complete` 会同步对主会话 + 每个 child 各发一次 `session/rename` RPC，**每次 timeout 20s**——UI 清理全排在后面，点完徽章看着展开视图久久不退。

**修法**：清 UI（清 DOM / `stage-empty` / `paintWelcome` / `centerHomeHero`）原样提到最前面同步执行；`complete` 请求改后台发起，响应只更新会话状态。加 `skipServer` 参数供演练复用。

★ `paintWelcome()` 调用点仍在同一函数内——selftest R40 的调用点白名单 `{init, newChat, finishSaConversationHome}` 不变。

**真机**：拦截 complete 请求人为延迟 1500ms，点徽章到回首页实测 **5ms**（旧实现要 ≥1500ms）。后台 complete 落地后仍停在首屏。

## 2. 演练模式跑完自动展开视图

**根因**：`pollTask()` 完成分支无条件 `renderTasks()` 展开日志，mock 任务也停在 `stage-run`。

**修法**：仅 `st.mock && st.status === 'done'` 时延迟 600ms 调 `finishSaConversationHome(true)`——演练不是 Super Agent 会话，不写 complete 状态机。真实任务行为不变，仍展开供查看产物 / 运行日志。

**真机**：演练完成 **659ms** 自动回首屏，`completeHits=0`（skipServer 生效）；真实任务仍 `stage-run`。

## 3. 输入框挤到视图上边、底部大片空白

**根因**（CDP 在 1118×600 视口量出）：

```
@media (max-height:660px){
  body.stage-run .runlog{flex:0 0 auto;max-height:52vh}
}
```

`flex:0 0 auto` 让日志区不再伸展。内容少时（排队态只有一行「等待该层开始输出…」）`#runlog` 只有 **103px**，输入框被顶到 y=137，底部 **464px** 全空白。用户截图正是这个状态——视口经 DPR 缩放后 ≤660px。

这条规则的意图是「矮屏长日志限高自滚、别把输入框挤出视口」。但 `.runlog` 基础样式已是 `flex:1 1 auto;min-height:0;overflow:hidden`，正文 `.runlog .runlog-body` 是 `overflow:auto`——自滚能力早就具备，`flex:0 0 auto` + `max-height:52vh` 多余且有害。

**修法**：矮屏规则改 `flex:1 1 auto;min-height:0;max-height:none`。

**真机**：

| | 修前 | 修后 |
|---|---|---|
| `#runlog` 高度 | 103px | 447px |
| 输入框 y | 137 | 481 |
| 底部空白 | 464px | 20px |
| 长日志自滚 | — | scrollH 3706 > clientH 393 |
| 正常屏（900px） | 输入框在底部 | 不变 |

## 判据

- 静态 `_probe_20261117_home_delay.py` **11/11**，含 3 个变异体有牙自检（删清 UI / 删 skipServer / 去 mock 条件都转红）；
- 真机 `_verify_20261117_home.mjs` **7/7**；
- 布局真机 `_verify_20261117_layout.mjs` **9/9**；
- fast_gate 32/0、App selftest 495/0。

截图：`docs/ui_verify_20261117/`（08 张：徽章点击后、演练自动回首屏、矮屏修复前后对比）。
