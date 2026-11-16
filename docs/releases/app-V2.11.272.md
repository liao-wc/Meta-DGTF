# App V2.11.272 发布说明

日期：2026-11-16
主题：自主任务归位配置页 / 侧边栏重复入口 / 首屏 logo 穿透

本轮只做**增量修复**，没有改配色、字号、间距、栅格或任何组件结构。中途为修标签被顶出而试加的两条限高 CSS **已撤销**，UI 保持原样。

## 1. 「队列任务和消费结果等标签去哪里了」

**实测**（CDP 量 DOM）：

| 元素 | y | 高度 |
|---|---|---|
| `.agent-toolbar` | 92 | 36 |
| `#agent-action-log` | 136 | 38 |
| `#sa-mission-sec`（自主任务） | 184 | **563** |
| `.agent-tabs` | **757** | 66 |
| `.agent-grid` | 831 | 146 |

`#view-agent` 是 flex column + `overflow:hidden`；`.sa-mission` 是 `flex:0 0 auto` 不收缩，而 `.sa-mission-log`（`white-space:pre-wrap`）和 `.sa-mission-list` 随日志行数 / 任务条数无限长高。卡片撑到 563px，把标签栏推到 757px —— 窗口稍矮就被 `overflow:hidden` 裁掉。

**修法**：按用户要求，把 `#sa-mission-sec`（63 行）整块从 `#view-agent` 搬到 `#view-agent-config`（确认弹窗之后、配置摘要之前）。

效果：

| | 搬之前 | 搬之后 |
|---|---|---|
| 自主任务卡片 | 在 Agent 面板 | 在 Super Agent 配置页 |
| `.agent-tabs` | y=757（窗口 1000 里勉强可见） | **y=194**（首屏稳定可见） |

**不需要改任何样式**。试加过的 `.sa-mission-log{max-height:96px}` / `.sa-mission-list{max-height:156px}` 已撤销，日志框与任务列表恢复原样。

Agent 面板现在的结构：`toolbar → 实时信息屏 → 标签栏 → 内容区`。

## 2. 「怎么又多了个调度面板」

`c92d6071` 把导航项换成「Super Agent」（新图标 + 新 tooltip）时，旧的「调度面板」按钮没删。两个按钮都是 `data-sheet="view-agent"`，指向同一个页面。

**修法**：删掉旧的那个，`data-sheet="view-agent"` 全页只剩 1 个。

## 3. 首屏 logo 穿透面板

`#sheet` 背景是 `rgba(11,13,18,.85)` 半透明，`#welcome`（logo + 标语）在 `body.stage-empty` 下常驻，于是从面板底下透上来压住自主任务卡片。`#rl-bar` 早有 `body.panel-open` 的 `opacity:0` 处理，`#welcome` 漏了。

**修法**：

```css
body.panel-open #welcome{opacity:0 !important;pointer-events:none !important}
```

与 `#rl-bar` 同一处理方式，不隐藏布局、不改变首屏本身的样子。

## 实机验收

`_verify_20261116_ui.mjs` —— 真 Edge（1600×1000）+ CDP 真点击 + 截图存 `docs/ui_verify_20261116/`，**25/25**：

| 检查 | 结果 |
|---|---|
| 侧边栏 view-agent 入口数 | 1 |
| 「调度面板」是否还在 | 不在 |
| 自主任务离开 Agent 面板 | 是（卡片/日志/列表三节点均不在） |
| 自主任务在 Super Agent 配置页 | 是 |
| 标签栏数量 | 10 |
| 标签栏位置 | `194~224`，view `83~978`，窗口 1000 |
| 首个标签可点 | `offset` 非零 |
| 10 个标签逐一点击 | 各自只显示对应区块 |
| 任务队列渲染 | 130 条，计数一致 |
| CADF 盲评卡片 | DOM 与文本都不存在 |
| 配置页「待人工确认」 | 按钮在，可点开 |
| 确认弹窗 | `display=flex`，清单 5 项 |
| 面板内 logo 穿透 | 无（截图 01 目视确认） |

截图：`01-agent-panel.png`（面板首屏，标签可见）、`02-agent-queue.png`（队列 130 条）、`03-sa-config.png`（配置页，含自主任务）、`04-human-confirm.png`（确认弹窗 5 项）、`05-agent-tabs.png`（回面板）。
