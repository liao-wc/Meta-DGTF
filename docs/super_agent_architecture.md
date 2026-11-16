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

## 六、离线判据（资源未就位也先行）

- `remote` 对话分支：AST 判据锁定「对话走 `complete`、任务走 `RemoteExecutor`」；mock `complete` 验证返回文本。
- `workbuddy_chat`：mock `codebuddy` 子进程返回 JSON，验证 `_extract_cli_answer` 提取。
- 全部判据零 API 成本，资源就位即可接通，不因缺资源而裸奔。
