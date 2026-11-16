# App V2.11.270 发布说明

日期：2026-11-16
主题：Agent 面板界面复原，「待人工确认」归位到 Super Agent 配置页

## 为什么改

2.11.264 删 CADF 盲评卡片时，那张卡片的头部嵌着「待人工确认」按钮。我把它挪到了 **Agent 面板工具栏**——那是用户的主界面，等于为了让一个入口不丢失，往主界面里塞了个新按钮。**方向错了**：这类运维/发布前确认属于 Super Agent 的配置范畴，不该占主界面。

## 改了什么

| 位置 | 动作 |
|---|---|
| `#view-agent` 工具栏 | 删掉按钮，「库去重」后直接是 `#agent-msg`（回到 2.11.262 之前的样子） |
| `#view-agent-config` 工具栏 | 新增「待人工确认（3/5）」，排在 `dgtf-agent-config-msg` 之前 |
| `#sa-human-confirm-modal` | 从 `#view-agent` 搬到 `#view-agent-config` 的 scroll 容器内 |
| `openSheet()` | 触发点从 `view-agent` 改为 `view-agent-config` |

## 一个不能省的细节：弹窗必须一起搬

弹窗是 `position:fixed`，看起来放哪都行。但它的祖先是 `.sheet-page`——非 active 时 `display:none`。**祖先 `display:none` 会把 fixed 子元素一起干掉**，所以只搬按钮不搬弹窗，点开就是空白，比不搬更糟。

同一条约束也解释了为什么弹窗不能留在 `#view-agent` 里由配置页的按钮去开。

## 验证

**结构探针** `_probe_20261116_cadf_tab.py` 44/44：

- 入口与弹窗都落在配置页区间：`agent@18911 < cfg@31258 < open@31578`，`modal@32096`；
- Agent 工具栏区间（`agent-kn-dedupe` → `agent-msg`）内不含 `sa-human-confirm`；
- 两个 trigger：`view-agent-config` 的有一个、`view-agent` 的没有；
- 按钮 id / 计数 span 全页唯一。

**真入口**（无头 Edge + CDP）：

| 检查 | 结果 |
|---|---|
| Agent 面板 `#sa-cadf-blind-sec` | 不存在 |
| 页面文本含「CADF 盲评」 | 不含 |
| Agent 工具栏 `agentToolbarClean` | `true`（无 `sa-human-confirm`） |
| 队列数量 | 130 |
| 配置页 `configActive` | `true` |
| 按钮在配置页 `btnInConfig` | `true` |
| 弹窗在配置页 `modalInConfig` | `true` |
| 点开后 `modalDisplay` | `flex` |
| 清单项数 | 5 |
| 统计 | 3/5 已确认 |
| 四个 tab | 任务队列 / 消费者结果 / 技术知识库 / Super Agent 会话，各自正确 |

## 边界

- 确认状态仍存 `dgtf_memory/human_confirmations.json`，接口 `/api/super_agent/human_confirmations` 未动；
- 后端 CADF 两个接口仍保留 + `_legacy_touch` 计数，出题仍走可区分性过滤；
- 这次只动入口位置，没动任何判定逻辑。
