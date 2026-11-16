# 项目三视角分析：架构 / 测试 / 发布

日期：2026-11-13
项目：Meta-DGTF App 2.11.105 + Engine V2.4.1 + Super Agent V2
结论：能力链已基本成形，生产级闭环尚未完成。架构可支撑生产，测试覆盖较广但门禁不稳定，发布流程仍未达生产放行条件。

## 一、架构视角

### 现状

| 层 | 位置 | 职责 |
|---|---|---|
| App | dgtf_app/ | Web/API、会话、Super Agent 控制台、DSH 桥接、任务审计 |
| Super Agent | dgtf_super_agent/ | 路由、编排、团队并行、Ticket/Mandate、Outbox、自学习 |
| DGTF V2 | dgtf_engine/dgtf_v2/ | 四层契约、调度、证据、EML、生产主链 |
| DSH | 外部进程 + App 桥接 | 长任务执行、子会话、工具调用 |
| 状态与证据 | dgtf_memory/、runs/、docs/ | JSON/SQLite 状态、验收、快照 |

### 主要优点

- V2.11.105 统一路由已落地：intent / executor / source / confidence / api_key_used 统一决策。
- Super Agent 已具备 Ticket、Mandate、Outbox、Worker 租约、Watchdog、重启恢复等生产化要素。
- App 侧已有单密钥策略与启动时环境镜像：Super_Agent_API_KEY 为主，兼容旧名。
- 四闭环、团队并行、本地/DSH/V2 执行路径均有真实运行能力。

### 主要风险

1. 单体 App 过大：dgtf_app/server.py 超过两万行，路由、会话、审计、DSH、Super Agent、发布逻辑混在一起，耦合高。
2. 状态一致性：统一控制、队列、快照、Ticket 分布在 JSON/SQLite 文件；多 App 实例/并发任务出现 latest 覆盖、验收锁竞争和重复监听（实测出现过 8765 多实例）。
3. 执行路径多：local/DSH/team/V2/answer/app_action 并存，结果统一与精确回复保真需要专门约束。
4. 密钥策略未完全统一：代码已支持 Super_Agent_API_KEY 优先并镜像旧名，但配置文件和 UI 仍大量引用 DGTF_API_KEY，迁移不彻底。
5. AGI 目标与现状有差距：当前是强编排的任务型 Super Agent，不是通用自主智能；缺少长期记忆评测、开放环境基准和泛化能力指标。

## 二、测试视角

### 已通过

- Super Agent 全量验收：10/10 suites PASS（local_sa_e2e、batch_stress、v2_chain、v2_auto_route、unified_route、unified_control、restart_recovery、goal_control_sync、goal_rearm、self_heal）。
- 统一验收矩阵：11/11 PASS（含 four_loop、local_complex、heal、recovery、team）。
- 路由专项：PASS。
- 密钥专项：PASS，且响应未泄露密钥。
- App 版本一致性、文件完整性、浏览器 E2E、App 审计：均 PASS。

### 未通过 / 不稳定

发布门禁当前为 23 PASS / 13 FAIL：

- V2.4.1 发布报告、收束报告缺失。
- CHANGELOG 头部没有 V2.4.1 段落。
- 缺少 V2.4.1 与 app-V2.11.105 标签。
- v2_tests 证据非全绿。
- acceptance / fidelity 证据过期。
- 四层 probe 版本仍为 V2.3.1，与 V2.4.1 不对齐。
- 最新真跑质量门 answer_quality=unverified。
- 最新真跑联网/工具遥测为 0，联网活动缺失。

### 测试体系问题

- 大量用例依赖真实 App/DSH/本地模型，受并发进程、端口、锁影响，结果可重复性不足。
- 共享控制文件导致用例之间互相覆盖，恢复/团队用例需要按队列记录或显式运行记录校验。
- 缺少统一 CI 入口与覆盖率门槛；单元测试（Super Agent 115 个）未作为发布硬门禁。
- UI 自动化曾出现浏览器栈崩溃，需固定浏览器/驱动版本。

## 三、发布视角

### 当前状态

- App：2.11.105
- Engine：V2.4.1
- 版本一致性：PASS
- 文件完整性：PASS
- 发布门禁：23 PASS / 13 FAIL → 不可生产放行

### 关键发布缺口

1. 当前版本缺 Git 标签：V2.4.1、app-V2.11.105。
2. 缺发布产物：V2.4.1-发布报告.md、V2.4.1-收束报告.md。
3. CHANGELOG 未记录 V2.4.1。
4. 文档版本不一致：dgtf_app/README 仍写 App 2.11.29。
5. 验收证据超过 24h，四层保真证据约 98h 未刷新。
6. 真实运行质量与联网遥测未达标，不能证明生产可用。
7. 未执行 git push；当前无正式远端发布。

### 生产放行建议顺序

1. 修 13 项发布门禁，优先补齐标签、发布报告、CHANGELOG、状态快照。
2. 重跑 V2 测试、四层 probe、fidelity 与 acceptance，确保版本 V2.4.1 对齐且证据新鲜。
3. 补一次真实联网/工具调用运行，质量门从 unverified 升到 verified。
4. 部署单实例锁（端口/leader lock），禁止 8765 多实例。
5. 把 Super Agent 全量验收 + 路由 + 密钥 + App 审计纳入统一 CI 门禁。
6. 清理密钥引用：配置与 UI 默认改用 Super_Agent_API_KEY，旧名只做兼容读取。
7. 再做一次端到端生产演练：App 重启、DSH 断连、任务中断、Outbox 重投、恢复续跑。

## 四、统一结论

- 架构：可用但偏重。分层清晰、能力齐全，但 App 单体与文件状态是生产稳定性的主要瓶颈。
- 测试：覆盖广、门禁弱。能力验收已通过，但发布门禁和真实运行质量仍未闭环。
- 发布：未达生产级。版本同步已通过，标签、报告、证据新鲜度和真实运行质量仍缺失。

最终判断：Super Agent 功能闭环基本完成，App 工程闭环部分完成，生产发布闭环未完成。
