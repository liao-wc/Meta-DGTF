# SA 架构收敛方案（对话优先）

## 0. 为什么用户会觉得乱：这不是错觉

以一句普通对话为例，当前最多可能经过：

```text
App server handler
  → agent_console 入口确定性动作
  → subprocess autonomous_runner
  → dgtf_arch 11 层（L0–L10）
  → oracle 选引擎（6 个名字）
  → backend_dispatch 选后端（remote/web/local/mission/...）
  → sa_core / agent_loop / RemoteBackend 三选一
  → 各自再做一遍最终答复处理
```

具体重复：

| 问题 | 现状 |
|---|---|
| 最终答复处理 | 之前分散在 sa_core / backend_impls / agent_loop / agent_console 4 处（今天已合并为 finalize_answer） |
| 意图识别 | chat_actions 正则表、backend_dispatch needs_tools/write_intent、sa_core evidence 判断、agent_loop 快速路径，各有一套 |
| 会话状态 | session history、sa_chat_profile、last_file、goals、审计、回收站，分别写在不同的地方 |
| 超时/兜底 | runner watchdog、agent_loop deadline、_exec_tool_timed、App cancel、release guard，各自一套 |
| 路由 | 入口动作能命中就绕开；没命中再由 oracle/dispatch 二次选路，同一句话行为可能波动 |
| 11 层 | 原本是深度任务/发布审计，现在日常对话也走，复杂度和收益不匹配 |

最近的 bug（“你好”答成巡检、目标查询答没权限、删除虚假声明、同句时快时慢）都来自这些重叠层。

## 1. 目标架构：只有两种模式

```text
UI → App /api/agent/autonomous/stream
      → ChatService.chat_turn（新，进程内，单一入口）
          1) Normalize：task + session + profile + instructions + reply_style
          2) SkillRouter：一张注册表（30 个确定性 skill）
             文件/追加/复制/移动/回收站/搜索/列表/目标/状态/时间/算术
             浏览器/OCR/桌面只读/能力卡/记忆/…
          3) ConversationEngine（LLM 人设对话）
             或 DeepEngine（agent_loop 工具循环 + 浏览器序列 + 代码任务）
          4) AnswerFinalizer：人味化 + 诚实护栏 + 产物回执 + 来源（唯一出口）
          5) TurnTrace：一条 JSONL（route/skill/model/tool/耗时/成本/错误）

DeepEngine 内部才使用：agent_loop + dgtf_arch L0–L10 + 发布审计。
日常对话默认不进入 11 层。
```

## 2. 收敛规则

```text
1. 一次请求只允许一个 route 决策；入口决定后，内部不得二次改路。
2. 所有确定性 skill 只在一张表注册：名称 / 触发 / 参数 / 风险级 / 超时 / 回执模板。
3. 最终答复只允许 finalize_answer 一个出口。
4. 会话状态只走一个 SessionStore（history + profile + last_file 合并）。
5. 普通对话（conversation）不启动子进程、不进 11 层；只有 deep 才进。
6. 每一个 turn 产生一条 trace，排障先看 trace，不再翻多份日志。
```

## 3. 迁移阶段

| 阶段 | 内容 | 风险 |
|---|---|---|
| P0（今天完成） | finalize_answer 唯一出口，替换 4 处；53 tests + 32 subtests 通过 | 低 |
| P1 | SkillRouter 注册表：合并 chat_actions / backend_dispatch / sa_core / agent_loop 的意图判断 | 中 |
| P2 | ChatService 进程内处理 conversation；子进程只留给 deep；删除重复入口动作 | 中高 |
| P3 | SessionStore + TurnTrace；history/profile/last_file 单写入口 | 中 |
| P4 | 删除废弃路由/开关；ADR + 复杂度与延迟指标 | 中 |

每阶段都必须保持 12+28=40 项对话回归全过，健康与余额指标不退化。

## 4. 非目标

- 不删除 dgtf_arch 11 层：它降级为 DeepEngine 的内部审计，不接管日常对话。
- 不动发布/自治/余额链路。
- 不做一次性大重写，按阶段小步迁移，每步可回滚。

## 5. 验收指标

```text
chat 路径模块数：6 → 3
意图表：1 张
最终答复出口：1 个
确定性动作 p95：<0.5s
普通对话 p95：<2s（不含联网搜索）
回归：40/40 保持
health=[]，pending=0，余额≥1
```

## 6. 今天已落地

- 新增 `chat_context.finalize_answer`，统一人味化 + 诚实护栏 + 产物回执。
- 替换 sa_core / backend_impls / agent_loop / agent_console 四处重复逻辑。
- 单元测试 53 passed + 32 subtests。

（P1 的 SkillRouter 是下一步，先做注册表与单 route，不动执行链。）