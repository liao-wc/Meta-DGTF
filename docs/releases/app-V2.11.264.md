# App V2.11.264 发布说明

日期：2026-11-16
主题：删掉 CADF 盲评卡片（保留待人工确认入口）+ 不再出废题

## 为什么删

数据集 `docs/context_ab_blind_latest.json` 30 道题里 **28 道 `baseline_answer == pruned_answer`** —— A/B 两个选项一字不差，点哪个都是噪音。这块卡片占着 Agent 面板首屏，评了也产不出任何判断。

上一版（2.11.262）先做了「废题不出」的过滤，可评池只剩 2 道；这版按用户要求把整块卡片去掉。

## 删了什么

| 位置 | 内容 |
|---|---|
| `index.html` | `#sa-cadf-blind-sec` 整块（题干容器 `#sa-cadf-blind-box`、统计 `#sa-cadf-blind-stats`） |
| `app.js` | `loadCadfBlind()`、`cadfBlindVote()`、`_cadfBlindCase` / `_cadfBlindBusy` 状态、`openSheet('view-agent')` 里的盲评拉取 |
| `style.css` | `.sa-cadf-blind` / `.sa-cadf-opt` / `.sa-cadf-actions` 三条（**仅**被该卡片使用） |

## 没删什么（关键）

**「待人工确认」按钮原本嵌在 CADF 卡片头部** —— 直接删卡片会连带丢掉 5 项安全确认（密钥轮换 / git 历史清理 / 凭据配置 / 注入审计清理 / 计费口径）的唯一入口。

处理：

- 按钮迁到 Agent 工具栏，位置在「库去重」之后、`#agent-msg` 之前，文案改为「待人工确认（3/5）」，默认值从错的 `0/6` 改成 `0/5`；
- 弹窗 `#sa-human-confirm-modal`、`loadHumanConfirmations()`、`saveHumanConfirmations()`、`.sa-cadf-q` 样式全部保留（弹窗正文行仍在用这个 class）；
- 入口 id 与计数 span 全页唯一，不会因为迁移留下两个。

## 后端接口：保留 + 计数

`/api/super_agent/cadf/blind/next` 与 `/vote` **不删**（外部脚本仍可调用），但接上 `_legacy_touch()`：

- 每次调用累加到 `dgtf_memory/api_usage.json`（`cadf_blind_next` / `cadf_blind_vote`）；
- 与 goal / missions / queue 同一套「按证据删接口」的口径 —— 连续 N 天为 0 再删，而不是拍脑袋。

出题侧仍走 2.11.262 的可区分性过滤：两侧答案归一化后相同就跳过，池空返回 `no_discriminative_cases`，`case_id` 保持原始下标（投票端靠 `idx % 2` 还原 ab/ba）。

## 验证

**结构探针** `_probe_20261116_cadf_tab.py` 43/43：

- DOM：`.agent-sec` 从 12 降到 11；`.agent-grid` 内仍 10（tab 0–9 不受影响）；组外只剩 `#sa-mission-sec`（旧选择器照样错位，收窄选择器的修复依然必要）。
- 删净：`sa-cadf-blind-sec` / `sa-cadf-blind-box` / `sa-cadf-blind-stats` 三个 id、`loadCadfBlind` / `cadfBlindVote` / `_cadfBlindCase` / `_cadfBlindBusy` / `sa-cadf-blind` 五个前端符号、三条 CSS 规则，全部为 0。
- 保留：`.sa-cadf-q` 在、弹窗三件套在、`loadHumanConfirmations` 仍被调用、入口 id 唯一、迁移位置正确（dedupe@20358 < open@20455 < msg@20647）。
- 接口：真实集 pool/rows = 2/30、`case_id=3`、A≠B、ab/ba 顺序正确；三个变异体（全同答案 / 唯一可评 / 空集）各自按预期返回。

**真入口**（无头 Edge + CDP，真点）：

| 检查 | 结果 |
|---|---|
| `#sa-cadf-blind-sec` 存在 | 不存在 |
| 页面文本含「CADF 盲评」 | 不含 |
| 点「待人工确认」 | 弹窗 `display=flex` |
| 弹窗清单项数 | 5 |
| 统计 | 3/5 已确认 |
| 四个 tab 对应 | 任务队列 / 消费者结果 / 技术知识库 / Super Agent 会话，各自正确 |
| `#agent-task-n` | 130 |

**接口实测**：服务重启到 2.11.264 后 `/blind/next` 返回 pool=2/rows=30、A≠B，`api_usage.json` 记下 `cadf_blind_next: 1`。

## 遗留

可评池只剩 2 道，且一道是裸的 `5.7 percent`、一道是完整句子 —— 格式差异肉眼可辨，评不出公平结论。CADF 要恢复使用，得先重造剪枝臂让它真改变答案。
