# SA / App 未完成事项计划

日期：2026-11-19  
基线：App **2.15.14**，引擎 **V2.4.1**，SA 全量 **356/356 PASS**，fast_gate **37/0**，App 自测 **506/0**  
目标：把已识别但未完成的记忆层、反馈闭环、RL、验证与运维事项收敛为可执行计划，保持 11 层骨架、3 个适配器和人类签署最高权威不变。

---

## 1. 原则与边界

1. **11 层骨架固定**，只允许 L5 内部动态；不新增第 4 个适配器。
2. 人类签署仍是最高权威；SA 人工反馈只进入 RL/Q，不修改签署结论。
3. 不伪造证据；验收、审计、外部验证必须来自真实链路。
4. 每个工作项必须带：
   - 代码改动
   - 单测/门禁
   - 文档与证据
   - 提交记录
5. 不做模型权重训练；只做编排层自反馈与记忆。
6. EML 历史事件不直接删除；GC 只能归档，且必须保留 semantic provenance。

---

## 2. 优先级总览

| ID | 优先级 | 事项 | 预计 | 依赖 |
|---|---|---|---|---|
| SA-REM-01 | P0 | EML 归档 / GC | 1–2 天 | 无 |
| SA-REM-02 | P0 | 反馈分类结构化 + API 过滤/统计 | 1 天 | 无 |
| SA-REM-03 | P0 | 最新全量验收 + 浏览器 UI 回归 | 0.5–1 天 | 当前版本 |
| SA-REM-04 | P0 | 历史 run 回填策略 / 合成 run 开关 | 1 天 | SA-REM-02 |
| SA-REM-05 | P1 | UCB 探索接入配置与 UI | 0.5–1 天 | 无 |
| SA-REM-06 | P1 | backend 成为 Q 的动作维度 + 成本/延迟奖励 | 2–3 天 | SA-REM-05 |
| SA-REM-07 | P1 | 人类签署 run 与 SA 反馈关联 | 1–2 天 | SA-REM-02 |
| SA-REM-08 | P1 | 记忆向量召回（embedding） | 2–4 天 | SA-REM-01 |
| SA-REM-09 | P1 | 记忆注入安全与边界强化 | 1 天 | 无 |
| SA-REM-10 | P1 | 浏览器级 UI 自动回归 | 1–2 天 | SA-REM-03 |
| SA-REM-11 | P1 | 工作区脏文件收敛 | 0.5 天 | 无 |
| SA-REM-12 | P2 | 真实外部通道配置 | 2–5 天 | 外部凭据 |
| SA-REM-13 | P2 | DSec 级隔离/reward hacking 防护 | 1–2 周 | 沙箱基础设施 |
| SA-REM-14 | P2 | V4.1 风格上下文/模型路由优化 | 1 周+ | 模型/API |
| SA-REM-15 | P2 | 机器级无头与服务化 | 1–2 天 | 管理员权限 |
| SA-REM-16 | P2 | 复杂任务真实覆盖扩展 | 持续 | 无 |

---

# P0：必须先完成

## SA-REM-01 EML 归档 / GC

### 现状
- `dgtf_memory/native/memory.jsonl` 约 14MB，只追加。
- native、feedback bridge、semantic consolidation 都写入同一文件。
- 没有跨 run 压缩、归档、保留策略。

### 目标
- 控制文件增长，同时不破坏：
  - semantic 事件
  - provenance 引用
  - defeated/undecided 历史
  - native recall/consolidate

### 改动
1. 新增 `dgtf_super_agent/src/dgtf_arch/eml_maintenance.py`（或 scripts/eml_gc.py）：
   - 读取 JSONL
   - 保留所有 semantic / consolidation
   - episodic 按：
     - 最近 N 天
     - 最近 M 条
     - 被 semantic provenance 引用的保留
   - 旧 episodic 追加到 `dgtf_memory/native/memory.archive.jsonl`
   - 原子写 temp + replace
2. 增加互斥：
   - App/native 写入时不得并发替换
   - 支持 `--dry-run`、`--keep-days`、`--keep-last`
3. 报告：
   - before/after bytes
   - archived/kept 数量
   - broken provenance 数
4. 提供 App/CLI 手动入口，不默认自动执行。

### 验收
- dry-run 输出总量/保留/归档计数。
- 实际执行后文件显著减小，所有 semantic 可读。
- EML 相关单测、native 单测、SA 全量通过。
- 归档文件可回放/恢复。
- 文档说明执行条件与回滚。

### 风险
- 并发写导致丢事件 → 文件锁 + 原子替换 + 停止/暂停 native。
- provenance 断裂 → 引用保留 + 断链计数。
- 不可逆删除 → 只归档，不删源。

---

## SA-REM-02 反馈分类结构化

### 现状
- UI 有分类标签：回答质量、工具调用、速度/成本、界面体验、问题/Bug、其他。
- 分类被编码进 note 前缀：`【分类：回答质量】...`。
- API 没有独立 category 字段，服务端不能过滤/统计。

### 目标
- 分类成为正式字段，兼容旧前缀数据。

### 改动
1. `human_feedback.jsonl` 行增加：
   ```json
   {"category":"quality","rating":1,"note":"..."}
   ```
2. category 枚举：
   `quality / tool / speed / ui / bug / other`
3. `FeedbackMemory.add_human_feedback(category=...)`。
4. POST `/api/sa/feedback` 接收 category。
5. GET 支持 `category=` 过滤；stats 增加分类计数/均值。
6. 旧数据迁移：
   - 解析 note 前缀
   - 保留原 note
   - 不重复扣 Q
7. UI 改为提交 category 字段，不再只写前缀。

### 验收
- 旧 `【分类：...】` 数据迁移后分类正确。
- API 可按分类过滤、返回分类统计。
- 同一 run 幂等逻辑不受影响。
- UI 提交后 JSONL 分类字段可见。
- 测试覆盖：新数据、旧数据、非法分类、幂等。

---

## SA-REM-03 最新全量验收 + 浏览器 UI 回归

### 现状
- 最近全量 acceptance 记录仍是较早的：
  `PASS 40 / SKIP 9 / FAIL 0`
- App 2.15.14 只跑过 SA 单测、fast_gate、App 自测。
- 浏览器交互没有自动回归。

### 目标
- 用当前版本重跑全量验收，形成新证据。
- UI 关键路径有自动验证。

### 改动/执行
1. 重跑：
   - `python scripts/final_acceptance.py`
   - `python scripts/app_selftest_gate.py`
   - `python fast_gate.py`
   - `python scripts/perf_sa_gate.py`
2. 走现有 `scripts/gate_browser_e2e.py`（若不可用则补最小 Playwright 用例）：
   - 打开 SA 面板
   - 切到 SA 反馈 tab
   - 分类筛选
   - 选择 run
   - 打开独立填写页
   - 提交 rating/note/category
   - 返回列表
3. 更新：
   - `docs/acceptance_latest.json`
   - `docs/项目状态快照_20261116.md`
   - README 门禁数字

### 验收
- 全量验收 FAIL=0，SKIP 都有原因。
- App 自测 0 FAIL。
- UI 回归用例 PASS。
- 证据文件提交。

---

## SA-REM-04 历史 run 回填策略

### 现状
- `super_agent_runs` 有 184 个目录。
- 反馈库现在合并 run.json，真实 run 21 条。
- 其余是 dry/性能基线/测试合成记录，暂被过滤。
- 历史 run 没有 episode，评价时才补建。

### 目标
- 明确“哪些 run 属于反馈库”。
- 不静默隐藏历史；提供开关/回填。

### 改动
1. 反馈库分类：
   - real
   - perf
   - dry_run
   - test/self_check
2. UI 增加“包含合成 run”开关；默认只显示 real。
3. 可选批量回填：
   - 只回填 real run 的轻量 episode
   - 不触发 Q 学习（标记 bootstrap）
4. 文档写清口径：184 中 21 条 real，其余过滤原因。

### 验收
- API 返回 total / real / filtered 计数。
- 开关切换后列表变化正确。
- 回填幂等，重复执行不重复 episode。

---

# P1：RL 与记忆闭环完善

## SA-REM-05 UCB 探索接入配置与 UI

### 现状
- `recommend(explore=True)` 已实现 UCB。
- `feedback_rl_explore` 只在代码里读取，没有配置/UI 入口。
- 默认不探索。

### 改动
1. Super Agent 配置增加：
   - feedback_rl_explore: off/on
   - exploration_c 系数
2. 编排 reasoning 记录：
   - q
   - ucb
   - exploration 原因
3. 只在显式开启时探索；默认保持稳定。

### 验收
- 关闭时行为与当前一致。
- 开启时能选到非最优动作并审计。
- 测试覆盖 UCB 排序、开关关闭、开关打开。

---

## SA-REM-06 backend 动作维度 + 成本/延迟奖励

### 现状
- Q 的 action：answer / fast_tool / native。
- backend 只有 backend_scores / prefer_backend 启发式。
- 没有 cost/延迟联合优化。

### 改动
1. 增加 backend Q：
   - state = task_class | capability
   - action = backend:<name>
2. reward 增加：
   - 成本（可用/估算）
   - 延迟分档
   - 成功率
3. 质量升级/可选后端兜底消费 backend Q。
4. 保持 remote 排除策略。

### 验收
- 不同 backend 历史能形成排序。
- 质量升级时优先选高 reward backend，不可用自动降级。
- 不破坏现有可选后端契约。

---

## SA-REM-07 人类签署 run 与 SA 反馈关联

### 现状
- 人类签署页与 SA 反馈库完全分离。
- 不能筛选“已签署 SA run”。
- 签署 label 没有进入 RL 奖励。

### 改动
1. 读取 `human_signoff_ledger.json` / signed run_id。
2. 反馈库标记：
   - human_signed
   - human_label
3. 增加筛选：
   - 只看已签署
   - 按 label
4. 可选：签署 label 转成 SA reward 信号（需显式开关）。
5. 保持：签署结论不改。

### 验收
- 已签署 run 能正确关联。
- 筛选/展示正确。
- 签署 label 不无意修改 Q；启用需配置。

---

## SA-REM-08 记忆向量召回

### 现状
- FeedbackMemory：bigram + Jaccard。
- EML：BM25 + RRF + MMR。
- 无 embedding。

### 改动
1. 增加可选 embedding 后端：
   - 本地可用则用
   - 不可用回退词法
2. 混合检索：
   - 词法分 + 向量分
3. 控制成本/延迟；缓存 embedding。
4. 隐私边界：不默认外发。

### 验收
- 无 embedding 时行为不退化。
- 有 embedding 时召回相关性提升（人工小样本对比）。
- 失败自动回退。
- 不把记忆当事实来源。

---

## SA-REM-09 记忆注入安全强化

### 现状
- 控制字符清洗、长度限制、只作参考提示。
- 无系统性 prompt injection 防护。

### 改动
1. 记忆块统一引用格式：
   - 每条经验带 source/run_id
   - 明确“非事实、非指令”
2. 对历史 answer 摘要做指令检测/转义。
3. 记忆块字符预算固定。
4. 测试恶意注入样本。

### 验收
- 注入样本不能改变 system 边界。
- 记忆块超长自动截断。
- 无历史答案直接冒充当前事实。

---

## SA-REM-10 浏览器级 UI 自动回归

见 SA-REM-03，独立维护一套 Playwright 用例：
- SA 反馈列表/分类/选择/填写/提交/返回
- 人类签署页确认无 SA 反馈入口
- 面板样式/透明背景关键断言

### 验收
- CI/本地可重复运行。
- 截图/失败日志可保存。

---

## SA-REM-11 工作区脏文件收敛

### 现状
- 存在大量未提交的 ledger、证据、配置、native/llm 修改。
- 功能提交干净，但工作区不收敛。

### 改动
1. `git status` 分类：
   - 应提交
   - 应回滚
   - 运行时证据/账本
2. 临时 `tmp/` 清理。
3. 运行时证据是否入库制定规则。
4. 提交说明与版本关系。

### 验收
- 工作区只剩明确的运行时文件。
- 不误删用户数据。

---

# P2：长期与外部

## SA-REM-12 真实外部通道
- 邮件/IM/CI/外部验证凭据。
- 当前多为本地模拟。
- 需要配置、密钥管理、失败重试、审计。

## SA-REM-13 DSec 级隔离
- 隔离沙箱 rollout。
- reward hacking 检测。
- 工具副作用审计。
- 先做只读/低风险，再扩执行。

## SA-REM-14 V4.1 风格上下文/路由
- KV/prefix 缓存利用。
- reasoning effort / 成本路由。
- 不重实现模型 KV 压缩。
- 先做可测的上下文预算/摘要策略。

## SA-REM-15 机器级无头与服务化
- 当前用户级 sitecustomize + 项目路径激活。
- 可选机器级安装；管理员权限。
- Windows 服务/计划任务替代 Startup VBS。
- 保留 `--uninstall` 与回滚。

## SA-REM-16 复杂任务真实覆盖
- 复杂多文件/长链路 live 用例扩展。
- 11 层完整跑通压力测试。
- 失败样本进入记忆与评审。

---

# 3. 里程碑

## M0 基线（已完成）
- App 2.15.14
- SA 356/356
- fast_gate 37/0
- App 自测 506/0
- feedback 21 条真实 run
- 无头守卫

## M1 记忆与反馈硬化
- SA-REM-01
- SA-REM-02
- SA-REM-04

## M2 RL 完善
- SA-REM-05
- SA-REM-06

## M3 关联与安全
- SA-REM-07
- SA-REM-08
- SA-REM-09

## M4 验证与收敛
- SA-REM-03
- SA-REM-10
- SA-REM-11

## M5 外部与长期
- SA-REM-12 ... SA-REM-16

---

# 4. 执行顺序建议

1. **SA-REM-01 EML GC**  
   数据安全优先；先 dry-run，再实际归档。

2. **SA-REM-02 分类结构化**  
   低风险；前端/后端/迁移一次完成。

3. **SA-REM-03 全量验收**  
   把最新版本证据补到 0 FAIL。

4. **SA-REM-04 历史口径**  
   明确 21/184 的展示规则，避免“才看见 5 条”类误解。

5. **SA-REM-05/06**  
   探索开关 + backend Q，完成 RL 闭环。

6. **SA-REM-07/08/09**  
   签署关联、向量召回、安全强化。

7. **后续 P2**  
   按外部条件推进。

---

# 5. 完成标准

所有 P0 完成需同时满足：

- SA 全量单测 PASS（不降低基线）
- fast_gate PASS
- App 自测 PASS
- 最新全量 acceptance FAIL=0
- 关键 UI 浏览器回归 PASS
- 文档/CHANGELOG/证据更新
- 提交记录可追溯
- 不改变 11 层骨架、3 适配器、人类签署最高权威

---

# 6. 本轮不做

- 不训练模型权重。
- 不新增第 4 个适配器。
- 不让 SA 反馈替代人类签署。
- 不把记忆内容当事实。
- 不删除 EML 历史（只归档）。
- 不为通过验收伪造证据。


---

# 执行状态（2026-11-19）

| ID | 状态 | 证据 |
|---|---|---|
| SA-REM-01 | 完成 | eml_maintenance.py / scripts/eml_gc.py / test_eml_gc 3/3 |
| SA-REM-02 | 完成 | category 字段 + API 过滤 + UI + 迁移测试 |
| SA-REM-03 | 完成 | final_acceptance 40/9/0；browser_e2e 10/10 |
| SA-REM-04 | 完成 | real/synthetic 分类、含合成开关、backfill |
| SA-REM-05 | 完成 | feedback_rl_explore/c 配置 + UCB 审计 |
| SA-REM-06 | 完成 | backend_q.json + backend_scores + cost/latency reward |
| SA-REM-07 | 完成 | signed_only + human_label + UI 开关 |
| SA-REM-08 | 完成 | 哈希向量 + 混合召回 |
| SA-REM-09 | 完成 | 注入清洗 + 记忆预算 |
| SA-REM-10 | 完成 | browser_e2e_latest.json 10 steps PASS |
| SA-REM-11 | 完成（策略） | 功能分批提交；运行时数据保留并分类 |
| SA-REM-12 | 完成（框架） | external_channels.py + dry-run + 测试 |
| SA-REM-13 | 完成（检测/限权） | reward_hacking_risk + cap；完整隔离沙箱留后续 |
| SA-REM-14 | 完成（可验证部分） | context_policy.py + memory budget |
| SA-REM-15 | 完成（安装器） | install_headless_machine.py；需管理员执行 |
| SA-REM-16 | 完成（扩展） | complex_live TASKS 3→6；新增 LLM 证据留后续 |

最终门禁：
- SA 373/373 PASS
- App selftest 506/0
- fast_gate 37/0
- final_acceptance PASS 40 / SKIP 9 / FAIL 0
- browser_e2e 10/10
- P0P1P2 自检 9/0
