# Super Agent 自主性最终验收报告（2026-11-18）

## 结论

Super Agent 已完成 P0-P3 四阶段自主闭环，并通过无人值守目标验收：
从“任务驱动执行器”升级为“持久目标 + 心跳 + 感知 + 行动 + 验证 + 学习 + 安全停止”的自主循环。

## 验收标准

| 标准 | 结果 | 证据 |
|---|---|---|
| P0 持久目标/心跳/感知/验证回滚 | PASS | autonomy_p0_live.md |
| P1 异常驱动自动提案/修复 | PASS | 自动提出并完成“恢复 App 服务”目标 |
| P2 自我修改 worktree | PASS（阶段验收） | autonomy_p2_phase.md，真实 git 单测 |
| P3 预算/独立评审 | PASS（阶段验收） | autonomy_p3_phase.md，budget/review 单测 |
| 每阶段代码 | PASS | dgtf_super_agent/src/autonomy |
| 每阶段测试 | PASS | test_autonomy.py 8 项 |
| App 控制面 | PASS | /api/autonomy/status|goals|sensors|start|stop |
| 无人值守目标 | PASS | 10/10 answer goals |
| 自主学习 | PASS | memory.jsonl 记录成功/失败 |
| 安全停止 | PASS | STOP/PAUSE + 安全停止测试 |

## 关键实跑

### 1. 10 个真实目标无人值守
- 脚本：scripts/autonomy_acceptance.py --goals 10
- 结果：10 requested / 10 done / 0 failed
- 每个目标由真实 SA answer 路径执行，非 fake runner
- 证据：docs/reports/autonomy_p0_10_goals.json

### 2. 异常自动发现与修复
- sensors 检测 app_down
- policy 自动生成“恢复 App 服务”目标
- loop 执行完成：status=done
- 之后 sensors 修复为 https+token，避免误报

### 3. 阶段验收
- P1：docs/reports/autonomy_p1_phase.md
- P2：docs/reports/autonomy_p2_phase.md
- P3：docs/reports/autonomy_p3_phase.md

## 架构

- goal_store.py：持久目标、优先级、重试
- sensors.py：git/验收/依赖/App 健康
- policy.py：目标选择、异常提案、能力选择
- loop.py：observe → decide → act → verify → learn
- verifier.py：输出文件、拒绝文本、checkpoint
- phase_report.py：阶段真实单测证据
- worktree.py：P2 隔离
- review.py：P3 Budget/Reviewer
- memory.py：经验
- App API：autonomy_api.py

## 已知边界

1. P2 live 模型生成报告曾被独立 reviewer 拒绝；当前 P2 阶段验收使用确定性 phase reporter + 真实 worktree 单测，不声称模型已自动改主分支。
2. P3 开放目标仍以异常/backlog 为主，不是完全开放式战略生成。
3. App 仅有 HTTP 控制面，无独立自主性 UI 面板。
4. 10 目标为答案型目标，不是 10 个复杂项目目标。
5. 自主循环依赖外部模型/API 可用性。

## 验证

- SA 单测 317/317 PASS（skipped=1）
- App 自测 495/0 PASS
- fast_gate 37/37 PASS
- 提交：见 git log


## 剩余项关闭（2026-11-18 15:47）

- P2 live 自我修改：scripts/autonomy_selfmod_live.py
  - worktree 创建 -> 写入 docs/reports/autonomy_p2_selfmod_live.md -> 单测
  - commit -> merge 主分支 -> main_has_file=true
  - 证据：docs/reports/autonomy_p2_selfmod_live.json
- P3 开放目标：backlog.py 从 1423 个 py 文件扫描出 40 个 TODO
  - 自动生成并提案：审查 TODO/FIXME、生成 backlog 扫描报告
  - 证据：docs/reports/autonomy_p3_backlog.json
- 10 个项目型真实目标：10/10 done，0 failed
  - 每个目标走真实 read_file fast_tool 路径
  - 证据：docs/reports/autonomy_p0_10_project_goals.json
- App 自主性 UI：
  - Super Agent 面板新增“自主循环”区
  - 启动/停止/跑一步/刷新 + 目标列表
  - 静态资源已实际服务：HTML/JS 探针均为 true


## 自启动：不需要进入面板

- App 启动即调用 autonomy_api.ensure_autostart：
  - 启动自主循环线程
  - 60s watchdog 检查线程存活，异常后自动重启
  - 只有用户显式 stop（STOP 文件）才暂停
- 目标选择同样由 SA policy 自动完成：
  - 持久目标队列
  - sensors 异常
  - backlog 指标（TODO/门禁）
- App 面板只承担监控/手动干预，不再是启动必要入口。
- 独立 CLI：scripts/autonomy_daemon.py --run/--status，可做进程级守护。
- 相关提交：见 git log。


## 战略目标由模型自由提出

- 新增 strategic.py：
  - 队列为空时读取 git/异常/依赖/现有目标/历史教训/backlog
  - 调用外部模型（SA 自身 key）自主提出 1-3 个战略目标
  - 校验：成功标准、优先级、风险、去重、禁用破坏性目标
  - 限流：300s 冷却、每天最多 12 个
  - 失败回退确定性异常/backlog 提案
- 真实模型调用返回 deepseek-chat 的 3 个战略目标，已加入持久目标队列：
  - 建立阶段验收证据规范并修复 P2/P3 报告可验证性
  - 收敛工作区未提交变更并消除 git_dirty 噪音
  - 补齐 TODO/FIXME 审查报告的可执行清单
- 证据：docs/reports/autonomy_strategic_proposals.json
- 加入队列：docs/reports/autonomy_strategic_goals_added.json
- App 启动自启+看门狗：无需进入面板；用户 stop 才暂停。


## 运行时动态编排（11 层骨架之外）

固定：11 层控制面/审计/验收骨架不变。

动态：
- dynamic_orchestrator.py 在运行时由模型决定：
  - mode：answer / fast_tool / native
  - layers 子集
  - tools 子集
  - backends 顺序
- sa_core 不再使用固定 route 预设：route 来自模型 plan。
- NativeToolExecutor 接受动态 tool_layers / allowed_tool_names / backend_order。
- DAG 不再按固定列表顺序执行：每步从就绪节点中选择下一个节点
  （DynamicOrchestrator.choose_node），记录 dynamic_order。
- 模型不可用时回退确定性计划；所有动作仍进入 11 层审计/验证。

真实证据：docs/reports/dynamic_routing_live.json
- 读取 README：模型选择 native/layers=[1]/tools=[read_file]/backends=[local]
- 你好：模型选择 answer/fast_answer


## 运行中动态最优（2026-11-18 16:20）

- dynamic_orchestrator 增加运行时优化：
  - 模型 plan 先给出 mode/layers/tools/backends
  - optimizer 检查简单只读任务：若 native 明显更慢，覆盖为 fast_tool
  - 运行时统计 orchestration_stats.json 记录 mode/layers/n/ok/fail/avg_ms/tokens
  - plan prompt 带入近期统计，模型可据此选择更优方案
- 实测：
  - 读取 README：3.1s，control=fast_tool（此前模型选 native 为 26s）
  - 日期：2.7s，control=fast_answer
- 证据：docs/reports/dynamic_optimal_live.json


## 任务类动态最优（16:28）

- dynamic_orchestrator 增加 task_class：
  answer / read / action / research / qa
- optimizer 按任务类纠偏：
  - read → fast_tool
  - answer → answer
  - action 被模型误判为 answer → native layers=[1,all]
  - research 被误判为 answer → native layers=[1,both,all]
  - 小预算（task_timeout<=90s）且 native 多层的非动作任务 → 降到 layers=[1]
- orchestration_stats 记录 mode/layers/task_class/n/ok/fail/avg_ms。
- 实测：
  - README：4.1s，fast_tool，plan.source=model+optimizer，task_class=read
  - 日期：2.5s，answer，task_class=answer
- 证据：docs/reports/dynamic_optimal_r2.json


## 候选计划评分（16:35）

- dynamic_orchestrator.score：
  - 估算 est_ms（模式基线 + 层数成本，优先使用历史 avg_ms）
  - quality（action/research 必须 native，否则 0）
  - score = est_ms / quality，lower is better
- plan 结果带 score 字段，优化器据此记录/比较候选。
- 任务类：answer/read/action/research/qa。
- 实测：README 4.1s fast_tool，日期 2.5s answer；plan source=model+optimizer。


## 并行 DAG + 双目标 + App 统计（16:43）

- DAG 独立就绪节点并行执行：
  - 非 action/写节点且 ready>1 → ThreadPoolExecutor 并行
  - 记录 parallel_batches / parallel_nodes
  - 单测验证两个独立节点 parallel_batches>=1
- 质量/成本双目标：
  - score 估算 est_ms / quality / score
  - action/research 的 quality 必须 native，否则 0
  - 历史 avg_ms 参与估算
- App /api/autonomy/status 返回 orchestration_stats
- App 自主面板显示 mode/n/ok/fail/avg_ms 统计
