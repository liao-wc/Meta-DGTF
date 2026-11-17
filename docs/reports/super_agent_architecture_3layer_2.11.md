# Super Agent 后端调度架构

> 版本：App 2.11.282（2026-11-17）· 引擎 V2.4.1
> 定位：Super Agent 输入框 = 对话与执行任务的**统一入口**；一条带留痕的降级链，逐层试跑，把过程与结果渲染到对话视图。

## 一、三层架构

```
┌─────────────────────────────────────────────────────────┐
│ 1. 路由层  needs_tools(task) → 对话 / 任务                │
├─────────────────────────────────────────────────────────┤
│ 2. 调度层  plan() 纯函数 → 质量优先的降级链 chain           │
├─────────────────────────────────────────────────────────┤
│ 3. 执行层  dispatch() 按 chain 试跑 → 失败降级 → 全程留痕   │
└─────────────────────────────────────────────────────────┘
```

- **路由层**：`needs_tools()` 按关键词判断「要动手」还是「纯对话」。对话→chat/hybrid 后端优先；任务→tools/hybrid 优先。
- **调度层**：`plan()` 是**纯函数**（不碰 IO、不探测网络），按「能力匹配 → quality 降序 → 成本 → 名字」排出一条 `chain` 与 `reasons`。`prefer_backend` 可把指定后端提到链首。
- **执行层**：`dispatch()` 逐条试跑，`ok=False` 就接力下一条（`dispatch_relay`），每个尝试都 `emit` 留痕，最终 `timeline()` 规范化成对话视图可渲染的 `[{type,text,ok}]`。

## 二、后端清单（能力 · 成本 · 质量 · 状态）

| 后端 | 路径 | kind | cost | quality | 状态（2026-11-17） |
|---|---|---|---|---|---|
| `remote` | DeepSeek 官方 API 底层直返 | hybrid | paid | **4** | ⚠️ 402 余额不足（代码已就位） |
| `workbuddy_chat` | codebuddy CLI 底层直返 | chat | external | **3** | ⚠️ CLI 未登录 + dist 缺完整入口 |
| `workbuddy_tools` | codebuddy CLI 工具池 | hybrid | external | 3 | ⚠️ 同 workbuddy_chat |
| `mission` | 本地只读 mission | hybrid | local | 2 | ✅ 可用（零成本） |
| `dsh` | DSH 外部服务 | hybrid | external | 2 | ⚠️ 需余额 |
| `deepseek_web` | DeepSeek 网页 DOM | chat | free | 1 | ⚠️ DOM 脆弱（指令型可用） |
| `workbuddy_web` | WorkBuddy 网页 shadow DOM | chat | free | 0 | ⚠️ 正文读不到（仅兜底提示） |
| `local` | 8773 本地模型 | chat | local | 1 | ❌ 非通用模型（默认关） |
| `actions` | 结构化动作 | tools | free | 0 | 条件启用（有动作清单） |
| `dry` | 演练 | hybrid | free | 0 | 条件启用（dry_run=true） |

**quality 语义**（越大越可靠/质量越高）：
- `4` 底层直返 API（完整文本、秒回、最稳）
- `3` 底层直返 CLI（完整文本，走账号登录态）
- `2` 本地/外部文本（零成本确定性 / DSH）
- `1` 网页 DOM（脆弱：思考截断、锚点易失效）
- `0` 网页 shadow DOM（读不到正文，仅兜底）

## 三、默认降级链

```
对话: remote(4) → workbuddy_chat(3) → workbuddy_tools(3) → mission(2)
      → dsh(2) → deepseek_web(1) → workbuddy_web(0)

任务: remote(4) → workbuddy_tools(3) → mission(2) → dsh(2)
      → workbuddy_chat(3) → deepseek_web(1) → workbuddy_web(0)
```

原则：**底层直返优先，网页 DOM 垫底**；同 quality 内成本从低到高；`prefer_backend` 可覆盖链首。

## 四、两条「底层直返」打通条件（需用户动作）

1. **remote（DeepSeek API）**：`.env` 里 `DEEPSEEK_API_KEY` 已配（`sk-ef0…`），但账户**余额不足（402）**。充值后即通——对话走 `OpenAICompatibleClient.complete` 直返完整文本，任务走 `autonomous`（function calling）。
2. **workbuddy_chat（codebuddy CLI）**：CLI 入口在 `E:\workbuddy\resources\app.asar.unpacked\cli\`，但 WorkBuddy 更新后 dist 只剩 `codebuddy-lite-wb.mjs`（无 `login` 命令），完整 CLI 缺失；且 CLI 登录态与桌面端不通用。需完整 CLI 或 CLI 登录态恢复。

两条都通后，对话首选 remote（秒回、最稳），workbuddy_chat 兜底，网页版仅作最后手段。

## 五、对话视图展示

`dispatch()` 的 `emit` 事件（`dispatch_plan` / `claim` / `sent` / `dispatch_attempt` / `dispatch_relay`）经 `timeline()` 规范化后写入 run 的 `timeline` 字段，App 前端在 `runlog` 区渲染「题目 + 过程时间线 + 最终答案（final）」。过程与结果同源渲染，不漂移。

### 视图输出格式（`/api/super_agent/unified/run` 返回的 `run` 对象）

实机已验证的完整结构（端到端：APP 输入 → dispatch → 后端 → 视图）：

```json
{
  "id": "sa-xxxxxxxxxx",
  "task": "你好",
  "mode": "dispatch",
  "created": 1731780000.0,
  "status": "done",              // done | error | running
  "ticket_stage": "done",
  "owner": "backend_dispatch",
  "final": "mission xxx done",   // ★ 最终回复正文（对话视图显示）
  "backend": "mission",          // ★ 实际响应的后端名
  "stop_reason": "ok",           // ok | all_failed | ...
  "attempts": [                  // ★ 每个后端的尝试记录
    {"backend": "mission", "ok": true, "note": "...", "ms": 1234}
  ],
  "plan": {"chain": [...], "reasons": [...]},
  "timeline": [                  // ★ 过程时间线（对话视图过程区渲染）
    {"type": "dispatch_plan",  "text": "调度链：...", "ok": true},
    {"type": "dispatch_attempt","text": "尝试 mission ✓：...", "ok": true}
  ],
  "dispatch_events": [...],      // emit 原始事件（后 40 条）
  "finished_at": 1731780020.0,   // 回复完成时刻（前端卡片时间角标）
  "elapsed_s": 21.9              // 真实耗时（attempts ms 之和，非时间差）
}
```

前端渲染契约：`final`（最终答案）+ `timeline`（过程）+ `attempts`（各后端留痕）+ `backend/status/stop_reason`（状态徽章）。四者同源，不漂移。

### 超级舰队：后端战力矩阵（2026-11-17 实测）

| 后端 | 类型 | 实测对话 | 实测任务 | 质量 | 成本 | 定位 |
|---|---|---|---|---|---|---|
| **remote** | hybrid | **1.1–1.7s** | **12–17s** | 4 | 付费 | ★主力：对话+任务双修，最快最准 |
| workbuddy_tools | hybrid | — | 32.6s | 3 | 外部 | 任务备份（真执行文件系统） |
| workbuddy_chat | chat | 20s | — | 3 | 外部 | 对话备份 |
| dsh | hybrid | 54.1s | — | 2 | 外部 | 长任务兜底 |
| mission | hybrid | 3.1s | — | 2 | 本地零成本 | 本地自检/推进（结果取自 mission.result） |
| deepseek_web | chat | 慢/不稳 | — | 1 | 免费 | 末位兜底 |
| workbuddy_web | chat | 慢 | — | 0 | 免费 | 末位兜底 |
| local / dry / actions / planned_actions | — | 不可用 | — | — | — | 条件性启用（见 available 原因） |

### 动态调度策略（`plan()` 纯函数）

1. **显式后端**（`backend=`）最优先：只跑它，不偷偷降级。
2. **意图分流**（`needs_tools()`）：
   - 动作词（写/改/删/建/执行/构建/部署）
   - **只读探查词（读取/查看/列出/搜索/分析/统计）** ← 关键：这些必须真实访问本地，
     交给纯对话模型会得到"我无法读取文件"的**假成功**
   - 工作区路径指代（`dgtf_app/`、`.py`、`/` 等）
3. **排序**：quality 降序 → 成本升序 → 名字。`prefer_backend` 可由调用方提到链首。
4. **降级**：逐链尝试，失败即降级，全程 `attempts` 留痕。
5. **写意图**（`write_intent()`）：写/执行类任务单独标记，供上层收紧权限或选更强后端。

**实测基线**（APP 入口，`dispatch=true`）：

| 任务 | 后端 | 耗时 | 结果 |
|---|---|---|---|
| 用一句话解释什么是递归 | remote | **1.2s** | 准确 |
| 读取 server.py 的 APP_VERSION | remote | 17.1s | `2.11.288`（精确到行号） |
| 创建探针文件 | remote | 14.5s | 文件真实落盘 |

## 五之二、满血能力（2.11.291）

### 1. 多轮上下文（`dgtf_super_agent/src/history.py`）

- 存储 `dgtf_memory/sa_dispatch_history.json`，按 `session_id` 隔离（默认 `current`）。
- 有界：每会话最多 12 轮、单条 4000 字符；空任务/空答案不入库；文件损坏降级为无历史。
- remote 走 `llm.chat(messages)` 完整多轮；workbuddy_chat 把历史压成「对话记录」前置。
- **实测**：先问「统计 src 下 py 文件」→ 75；再问「刚才那个数字里有多少个在 adapters」
  → 准确答「12 个」并解释「75 = 顶层 + 各子目录之和」。

### 2. 实时过程（async dispatch + emit 透传）

- `dispatch` 支持 `async=true`：POST 立即返回（实测 **0.05s**），后台线程执行。
- `emit` 每步刷新 `run.timeline`（≥0.7s 节流；plan/attempt/error 必写）。
- `RemoteExecutor` 原来把执行事件收进本地列表**从不外传** → 已加 `emit` 透传。
- `timeline()` 补齐 `start/phase/tool_call/tool_result/text/error/retry/delegate`
  中文可读映射（原来只显示裸类型名）。
- **实测**：浏览器提交后即刻显示「⏳ 思考：我先列出目录结构…」，随后逐条出现
  「工具 run_shell → 结果 ✓ → 阶段 1 done → 阶段 both start：验证与对撞」。

### 3. 联网能力（`dgtf_super_agent/src/web_search.py`）

**用 DeepSeek 官方 Search / Fetch API**（2026-10-17 上线）：

| 接口 | Endpoint | 计费 | QPS |
|---|---|---|---|
| Search | `POST https://api.deepseek.com/v1/tools/search` | ¥5/千次成功请求 | 100 |
| Fetch | `POST https://api.deepseek.com/v1/tools/fetch` | ¥5/千次成功请求 | 25 |

- 鉴权与模型同一个 key（Bearer），账单同源，不额外配置。
- **Search 特性**：官方自研搜索引擎，返回 `summary`(600-800 字给模型读)、
  `snippet`、`authority`(0-4 权威度)、`rerank_score`、`date`；
  支持搜索语法 `site:` / `-site:` / `"精确短语"` / `lang:` / `after:` / `before:`。
- **Fetch 特性**：返回干净 Markdown 正文（自动去导航/广告），失败码有语义
  （403 安全策略 / 404 抓不到 / 429 限速）。
- **任务侧**：注入 `search_fn`，Agent 可自主调 `web_search` 工具；
  `_fetch` 工具优先官方 Fetch，失败才退回 urllib 直抓（标注 `via`）。
- **对话侧**：实时词（今天/最新/新闻/天气/股价/汇率/发布…）触发 RAG 预检索，
  **优先采用 authority ≥ 3 的权威结果**，资料拼进 system prompt 并要求标注来源。
- `allow_web=false` 可关闭（离线/隐私场景）。
- **实测**：「最近 DeepSeek 官方发布了什么新东西？」
  → 给出 V4-Flash 公测(2026-07-31)、V4.1-Flash-1017(10月17日)、
  Toolathlon 70.3、Search/Fetch 定价等精确事实，带时间线结构。
  对比旧 Bing HTML 抓取只能给"新闻网站列表"——质量差一个量级。

### 三道闸（满血不等于失控）

| 风险 | 防护 | 实测 |
|---|---|---|
| 越界写 | 路径 `..` 守卫 + 模型自拒 | `../_escape_probe.txt` 未生成 ✅ |
| 长任务误杀 | async 超时 90s → **300s**（可配） | 复杂检查 28.1s 正常完成 ✅ |
| 上下文爆炸 | 12 轮 / 4000 字符上限 | 30 轮写入后只留 12 轮 ✅ |

## 六、离线判据（资源未就位也先行）

- `remote` 对话分支：AST 判据锁定「对话走 `complete`、任务走 `RemoteExecutor`」；mock `complete` 验证返回文本。
- `workbuddy_chat`：mock `codebuddy` 子进程返回 JSON，验证 `_extract_cli_answer` 提取。
- 全部判据零 API 成本，资源就位即可接通，不因缺资源而裸奔。

> 本文件是 2.11.x 三层调度架构的历史快照，已被 2.12.0 的 DGTF 完整架构（11 层）取代。
