# Meta-DGTF 道生三阶模型 · 当前版本验收报告

**报告日期**：2026-11-06  
**报告版本**：Current-20261106  
**取代**：docs/验收报告_DGTF_灵魂注入_阶段4_20261105.md（历史报告，保留不再更新）  
**引擎**：Meta-DGTF-V2.3.1  
**App**：2.3.15  
**最新提交**：ccef202

---

## 0. 结论

当前版本已完成：

- checkpoint 不是终点，解决/收敛才停；
- 大螺旋选路 + 小螺旋层内推进；
- 四路线状态驱动，可重复、可跳转；
- dgtf_oracle 从问题/子目标显化为可应用机制；
- 校准融合 oracle 成为 CLI 默认选路器；
- oracle 中间状态跳转真实可跑；
- 真实云双任务并发并均收敛；
- App paused 状态、暂停按钮、resume 接口、预算守卫闭环；
- 严格验收与保真门禁通过。

当前验收：

```text
离线验收：134/134 PASS
保真门禁：274/274 PASS
Claims Audit：PASS
```

边界（未闭合）：

- 人类正式签署（按要求单独排除）；
- 真实云 n>=20 配对统计；
- 浏览器按钮点击自动化；
- 历史 dry 测试夹具不作为真实证据。

---

## 1. 设计原则

### 1.1 可道之道不是道

所有产物、报告、结论都只是：

```text
对本次运行的可追痕迹
不是 Dao 本身
不是绝对真理
```

因此报告必须保留：

- 不确定性；
- 失败/未完成；
- provenance；
- 不能把近似 oracle 冒充真 oracle。

### 1.2 checkpoint 不是终点

路线到终点只代表：

```text
可换路 / 可恢复 / 可审计
```

只有：

```text
问题解决
或 命题收敛
```

才 stop。

### 1.3 两级螺旋

```text
小螺旋：层内多圈，目标完成即停，预算上限则 unfinished
大螺旋：选路、跳层、检查点换路，直到最终收敛/解决
```

### 1.4 四路线状态驱动

```text
descend            1 → 0
ascend             0 → 1
dialectic_descend  1 → 0 → 1 → all
dialectic_ascend   0 → 1 → 0 → all
```

不是固定循环；可重复、可重排、可跳转。

### 1.5 截断与暂停

```text
paused / 预算截断 → resume 原路线
checkpoint        → 可换路
solved / converged → stop
无 ckpt 到终点截断 → P6 按检查点处理
```

---

## 2. 当前架构

### 2.1 入口与路线

```text
Route Contract
  start / prefix / end
  checkpoint 语义
  end 不等于 solved
```

### 2.2 小螺旋

```text
每层多圈
目标完成即停
预算上限 → unfinished
进入层必须有圈数与停止理由（I5）
```

### 2.3 大螺旋

```text
BigSpiralRunner
  route selection
  attempts
  checkpoint 换路
  resume 原路线
  final stop contract
```

### 2.4 停止决策

```text
solve_decision
  stop / continue / resume / checkpoint_only
  solve_stop
  converge_stop
  paused
  budget_hit
  route_end_reached
  answer_contract_coverage
  thesis_converged
```

---

## 3. dgtf_oracle 设计

### 3.1 来源

oracle 标签来源不是隐藏神秘物，而是：

```text
问题本身
子问题
子问题可判性
运行时状态
```

映射：

```text
unknown     → descend / 0
construct   → ascend / 1
integration → dialectic
complete    → all / dialectic
```

### 3.2 单源

`DGTFOracle.choose()`

依据：

- 问题文本；
- 子问题聚合；
- answers/unknown/tension 状态；
- 校准方向。

### 3.3 校准融合

来源准确率（20,000 仿真）：

| 来源 | 单源准确率 |
|---|---:|
| question | 73.31% |
| decidability | 77.55% |
| runtime | 69.70% |

朴素融合失败：

```text
66.64%（低于最佳单源）
```

按可靠性 log-odds 校准后：

```text
91.98%（最佳单源 83.14%）
```

结论：

```text
来源多不等于接近 oracle
按可靠性加权才接近
```

### 3.4 默认切换

用户明确授权默认切换。

CLI 默认：

```text
--selector dgtf_oracle_fused
```

回退：

```text
--selector heuristic
--selector dgtf_oracle
--selector portfolio
```

说明：

```text
默认切换是用户授权 + 仿真/真实证据
不是真实 n>=20 的统计显著证明
```

### 3.5 中间跳转

真实运行：

```text
0 → 1 → 0 → both → all
dgtf_oracle：integration→both
```

产物：

```text
fidelity = 1.0
hard_failures = []
```

严格 I5 通过。

---

## 4. 产物与追溯

### 4.1 md 与 packed 同源

引擎：

```text
save_result(result)
  ├─ 写 <ts>_<问题>.md
  └─ 写 <ts>_<问题>.packed.json
```

- md：人类可读渲染；
- packed：全量结构化字段；
- 两者由同一次运行写出。

### 4.2 v2 产物报告模板

主 md 由 v2 模板生成：

```text
# Meta-DGTF · 问题

> v2 产物报告 · 结论先行 · 细节后置

0 一页摘要
1 运行档案
2 路线与停止决策
3 四层发现
4 张力与未决
5 落地
6 质量与审计
7 追溯
```

特点：

- 一页摘要先给问题、结论、停止、收敛、质量、路线、选择器；
- 四层发现只放每层摘要，全文在 legacy/packed；
- 张力、落地、审计、追溯各自成节；
- 旧版全文保留为同名 `.legacy.md`；
- 全量字段仍为同名 `.packed.json`。

这样 md 是阅读层，legacy 是旧全文，packed 是权威结构化层。

### 4.3 追溯链

```text
md 段落
→ packed 字段
→ provenance（引擎版本/文件/提交）
→ 严格门禁
```

### 4.4 例外

```text
partial.md        App 取消后从日志重建，单独标记
history_repaired  修复副本，不是原始产物
dry-layer 包      零成本测试夹具，不作为真实证据
```

---

## 5. App 与多任务

### 5.1 paused 状态

引擎 pack paused：

```text
task.status = "paused"
task.pack_id
task.ckpt_path
```

App：

```text
发送按钮第三态 ⏸
点击 → POST /api/tasks/<id>/resume
成功 → running，按钮变 stop
```

真实 E2E：

```text
20261106_092316_8550dd  paused
→ resume
20261106_092629_8a5b1b  running
```

测试任务已取消，避免额外消耗。

### 5.2 预算守卫

显式低预算：

```text
max_tokens=120000
→ budget_guard 尊重该上限
→ 可真实 paused
```

预算档：

```text
low    120k / 5min
medium 400k / 10min
high   900k / 20min
```

### 5.3 并发锁

```text
QuestionLock
  同题互斥
  异题并行
  唯一 DGTF_RUN_ID
  CLI 只找自己的 pack
```

真实云双并发（medium）：

| 任务 | tokens | 结果 |
|---|---:|---|
| 规则如何影响创新？ | 120,774 | 契约1.0，收敛 stop |
| 如何保留退路？ | 119,173 | 契约1.0，收敛 stop |

合计：

```text
约 24 万 tokens
两个 unique pack，无覆盖
```

### 5.4 oracle 面板

App 读数：

```text
oracle_panel
selector / need / family / solve_stop
```

已实测可见。

---

## 6. 证据矩阵

| 主张 | 证据 | 类型 |
|---|---|---|
| oracle 中间跳转 0→1→0→both→all | docs/real_oracle_jumps_i5_pass_latest.json | 真实云 |
| 融合 oracle 仿真 99.82% vs 91.29% | docs/real_scenario_simulation_latest.json | 仿真（395真实pack特征） |
| 校准融合 91.98% vs 83.14% | docs/oracle_sources_calibrated_latest.json | 仿真 |
| 真实双并发均收敛 | docs/real_dual_concurrency_converged_latest.json | 真实云 |
| paused→resume E2E | docs/real_paused_ui_e2e_latest.json | 真实 App/API |
| 4 案例统计 | docs/real_oracle_case_matrix_latest.json | 真实云 |
| n=4 不显著 | docs/oracle_stats_n4_latest.json | 统计 |
| 全历史审计 | docs/historical_i5_audit_latest.json | 审计 |
| 历史修复 | docs/history_repair_audit_latest.json | 审计 |
| 验收 | docs/acceptance_dgtf_soul_latest.json | 门禁 |
| 保真 | docs/fidelity_gate_latest.json | 门禁 |

---

## 7. 验收与门禁

```text
验收：134/134 PASS
门禁：274/274 PASS
Claims Audit：PASS
App：2.3.15
引擎：2.3.1
```

历史包：

```text
395 个
347 clean
48 初始失败
30 实质修复
18 dry-layer 测试夹具
0 未分类不可修
```

修复副本：

```text
_audit_tmp/history_repaired/
30 个全部 clean
```

---

## 8. 未闭合边界

### 8.1 人类签署

按用户要求单独排除，不由 AI 冒充。

### 8.2 真实 n>=20 统计

当前真实：

```text
n=4
4/4 成功
Wilson CI 0.51–1.0
bootstrap p=0.593
```

不能宣称融合显著优于默认；默认切换依据是用户授权 + 仿真 + 真实案例。

### 8.3 浏览器自动化

paused 状态机/API 已真实 E2E；浏览器按钮点击自动化未做。

### 8.4 历史 dry 夹具

18 个 dry-layer 包是零成本测试夹具，不作为真实历史证据。

---

## 9. 提交

```text
ccef202  App paused low-budget E2E + resume；预算守卫；117/117，257/257
5a5e277  真实云双并发 medium 均收敛；114/114
3e1c06a  真实云双并发 low paused；113/113
7b034ee  ops：并发锁、oracle面板、预算档、修复副本门禁；112/112
2a1701c  并发锁 + 唯一run id；111/111
```

---

## 10. 结论

```text
机制：完成
真实运行：完成阶段性验证
并发：真实双任务收敛
App paused：真实闭环
验收：134/134
门禁：274/274
人类签署：未做（按用户要求排除）
统计优越性：未证实
```

这份报告取代阶段4报告，作为当前版本的可审计 MD 说明。


## 7.88 在线来源校准（2026-11-06 10:39）

来源准确率发生阶段漂移时：

| 策略 | 命中率 |
|---|---:|
| 静态权重 | 77.04% |
| 最佳单源 | 79.34% |
| 在线校准 | **86.19%** |

```text
question=1.211
decidability=1.346
runtime=0.828
```

证据：docs/oracle_online_calibration_latest.json


## 7.89 在线校准接入 oracle（2026-11-06 10:41）

DGTFOracle 现在支持：

text
observe_result(result)
  收敛/解决结果作为弱反馈
  更新 question/decidability/runtime 权重
  持久化到 outputs/_oracle_calibration_state.json
choose_fused() 使用在线权重


CLI 在找到自己的 pack 后调用 observe_result；未收敛不更新。

测试通过：

text
TOTAL 0 FAIL online oracle integration:
converge feedback updates persisted source state and fused choice


验收 120/120，门禁 260/260。


## 7.90 对抗来源下的可信门控（2026-11-06 10:43）

当 runtime 来源长期恶意/漂移（准确率 10%）时：

| 策略 | 命中率 |
|---|---:|
| 静态全源融合 | 82.92% |
| 在线全源融合 | 80.92% |
| 在线 + 可信过滤 | **83.36%** |

规则：来源观测后准确率 < 0.5 时，不再给投票权。

结论：

text
在线校准不能无条件信任所有来源
低可靠来源必须被门控排除


证据：docs/oracle_confidence_gate_latest.json


## 7.91 oracle 主动取证（2026-11-06 10:44）

低置信时不再硬选，先做一次探针：

| 策略 | 命中率 |
|---|---:|
| 被动融合 | 86.22% |
| 主动探针 | **92.51%** |

探针率：

text
10.33%


结论：

text
oracle 的最优动作不一定是立刻选路
低置信时用少量探针换取更高确定性


证据：docs/oracle_active_probe_latest.json


## 7.92 真实包一致性审计（2026-11-06 10:46）

在 119 个有可判性来源的真实 pack 上：

| 项 | 一致率 |
|---|---:|
| 可判性来源 vs 实际路线族 | 37.82% |
| 融合预测 vs 实际路线族 | 42.86% |

这不是 oracle 正确率，而是 oracle 预测路线族与引擎实际执行路线族不一致。

```text
不能拿历史实际路线当 oracle 真值
oracle 的真实标签仍需独立任务成功判定
```

证据：docs/oracle_real_consistency_latest.json


## 7.93 在线oracle真实单跑与防单例污染（2026-11-06 10:53）

真实 medium 单跑：

text
route=descend；attempts=1
contract=1.0；thesis=True；stop=True
tokens=113,956；wall=242s


发现：单次收敛会把 decidability/runtime 权重一次压到负值。

修复：

text
每源至少 3 次观测，才允许替换静态权重
单次反馈只记录，不立即生效


证据：docs/real_online_oracle_latest.json


## 7.94 真实低档批量（2026-11-06 11:01）

四个真实 low 档案例并发：如何平衡探索与利用？/如何判断理论是否可证伪？/城市热岛效应为何夜间更强？/如何设计可恢复的工作流？

| 项 | 值 |
|---|---|
| 案例数 | 4 |
| paused | 4 |
| 收敛 | 0 |
| 总tokens | 213232 |

```text
低预算批量可并发执行
但全部预算截断，不能冒充成功
```

证据：docs/real_batch_low_paused_latest.json


## 7.95 真实 n=20 案例覆盖（2026-11-06 11:22）

20 个真实 medium 单跑，默认 fused：

| 项 | 值 |
|---|---|
| n | 20 |
| stop | 20/20 |
| 契约1.0 | 20/20 |
| 总 tokens | 2,390,161 |

覆盖问题包括：


规则与创新、保留退路、群体极化、复杂系统风险、方案评估、
公平分配、探索利用、不确定决策、可证伪性、可恢复工作流、
城市热岛、长期项目风险、认知偏差、反馈循环、制度僵化、社会信任


证据：docs/real_n20_success_matrix_latest.json

边界：这是同策略真实案例覆盖，不是 fused vs heuristic 的配对比较。


## 7.96 真实配对 fused vs heuristic（2026-11-06 11:43）

同20个问题、同 medium 预算、单 attempt：

| 策略 | 收敛 | 契约1.0 | 平均 tokens |
|---|---:|---:|---:|
| fused | 20/20 | 20/20 | 119,508 |
| heuristic | 20/20 | 20/20 | 120,420 |

```text
fused 与 heuristic 在本批均 20/20 收敛
token 均值差约 912（0.76%），不足以证明优越
```

结论：配对比较已完成，但没有证明 fused 更好。默认切换依据是用户授权 + 仿真，不是本配对显著性。

证据：docs/real_paired_fused_vs_heuristic_latest.json


## 7.97 配对质量审计（2026-11-06 11:45）

对 fused / heuristic 各 20 个真实案例读取 quality：

| 策略 | answer_quality | answer_ready |
|---|---:|---:|
| fused | unverified 20/20 | false 20/20 |
| heuristic | unverified 20/20 | false 20/20 |

关键：


契约覆盖 1.0 ≠ verified 答案
收敛 stop ≠ answer_ready


所以此前“20/20 收敛契约1.0”只能说明流程完成，不能说明答案质量已验证。

证据：docs/real_paired_quality_latest.json


## 7.98 配对质量代理分（2026-11-06 11:47）

由于 answer_quality 全部 unverified，构造结构化代理分（契约/命题/引用/结构化字/答案长度/缺口）。

| 策略 | 平均代理分 | 中位 |
|---|---:|---:|
| fused | 0.776 | 0.800 |
| heuristic | 0.780 | 0.804 |

```text
fused 与 heuristic 质量代理分几乎相等
差异不足以支持 oracle 优越性
```

证据：docs/real_paired_quality_proxy_latest.json


## 7.99 oracle 改为任务需求+状态联合决策（2026-11-06 12:06）

```text
task_family = need → descend/ascend/dialectic
state_family = unknown/answers/tension → descend/ascend/dialectic
一致 → select
冲突 → 任务族优先，action=probe
任一方为 dialectic → 桥接 dialectic
```

权重：task 0.6、state 0.4；dialectic 方向仍由答案/未知比决定。

测试：一致 select，冲突 probe；验收131/131，门禁271/271。


## 7.100 任意四层+路径状态跳转（2026-11-06 12:12）

```text
choose_jump = 任务need + 当前状态评分
允许任意层：0 / 1 / both / all
允许回跳/重访，不再强制未访问层
记录 from → path → target
```

评分：task preference + unknown/answers/threads/residual + visited/current 惩罚。

测试：integration→both（0→both）；unknown 从 all 回跳 0。验收132/132，门禁272/272。


## 7.101 跳转policy也由任务+状态决定（2026-11-06 12:15）

```text
pref_policy = need → descend/ascend/dialectic
target_policy = 目标层 → descend/ascend/dialectic
state = threads/unknown/answers/residual/current
→ 对三条policy评分
```

允许任意 policy，不写死映射；返回 policy_scores/policy_why。

测试：both→dialectic，0→descend，1→ascend。验收133/133，门禁273/273。


## 7.102 oracle跳转与状态机一致（2026-11-06 12:21）

```text
layer_state_machine 消费 choose_jump：
  layer 任意（含回跳/重访）
  policy 入队 queue_policy
  path 语义由 from→target 记录
  pools 传入，任务需求不再缺失
```

修复前：只允许未访问层、policy 被忽略。

测试通过；验收134/134，门禁274/274。


## 7.103 JumpStack 正式接入（2026-11-06 12:38）

```text
LayerScheduler.__init__ 创建 JumpStack
request_jump → jump_layer 压帧
mark_executed → on_executed 弹层帧/回父帧
jump_policy → jump_policy 压policy帧
snapshot → 保存 depth/current/frames/trace
```

父子调用栈不再只是旁路模块；主状态机开始维护帧栈。

测试通过：request_jump push/execute pop/policy push/snapshot。验收134/134，门禁275/275。


## 7.104 JumpStack 快照与 ckpt 恢复（2026-11-06 12:42）

```text
LayerScheduler.snapshot() → jump_stack depth/current/frames/trace
_ckpt_snapshot() → layer_scheduler 快照
load_resume_snapshot() → layer_scheduler
run() 创建调度器后 restore_jump_stack()
```

帧栈现在可以随 paused ckpt 保存并恢复；测试覆盖 snapshot→restore→当前帧。

验收134/134，门禁275/275。


## 7.105 帧栈真实 paused→resume E2E（2026-11-06 12:49）

真实任务：

```text
paused 20261106_124523_c40152
ckpt 20261106_124539.json：jump_stack depth=2 frames=2 current=layer/1
resume 20261106_124632_57f75b → done
```

发现并修复：恢复后已完成层的帧未回收 → restore 时按 completed_layers 回收。

兼容/去重：旧 ckpt 无 layer_scheduler → 空恢复不报错；pending_jumps 为唯一触发源，JumpStack 只维护父子帧。

测试通过；验收134/134，门禁276/276。

边界：修复后的真实 paused→resume 未二次重跑。


## 7.106 帧栈修复后E2E与final settle（2026-11-06 13:02）

第二次真实 paused→resume：

```text
paused 20261106_125756_e20a75
resume 20261106_125846_f7d489 → done
ckpt depth=2 current layer1
最终 pack 仍 depth=2 current both
```

发现：final 落盘时已完成层帧尚未回收。

修复：保存前 settle_jump_stack(completed_layers)，回收已完成层帧。

证据：docs/jump_stack_paused_resume_fix_e2e_latest.json

边界：settle 修复后的真实 E2E 未再重跑；单测通过。验收134/134，门禁277/277。


## 7.107 settle后真实resume E2E（2026-11-06 13:18）

CLI 真实流程：

```text
paused run_20261106_130706_26072_d054f441（ckpt depth1）
resume js_resume_final → stop=True
final stack depth=2：root policy done + 未执行的 both layer 帧
```

发现：root_done 后仍有 pending 子帧残留。

修复：settle 时若 root_done，删除所有未执行子帧，只留根帧。

测试：settle prunes pending child frames when root done。

证据：docs/jump_stack_settle_real_e2e_latest.json

边界：修复后最终真实 resume 未重跑；单测通过。验收134/134，门禁277/277。


## 7.108 最终真实 paused→resume 帧栈闭环（2026-11-06 13:29）

```text
paused run_20261106_132010_11372_5b69df85
resume js_final_verify → stop=True
final jump_stack depth=1 / frames=1 / root_done=True
```

这是 settle root_done prune 修复后的真实重跑；帧栈最终回到单根帧。

证据：docs/jump_stack_final_verify_latest.json

验收134/134，门禁278/278。


## 7.109 引擎集成桥（2026-11-06 13:47）

新增 engine_bridge：

```text
budget_limits(tier) → low/medium/high
enrich_oracle_panel(result) → task/state/action/policy/path 审计字段
learn_from_result(result) → 幂等在线学习（按 pack id 去重）
```

接入：save_result 保存前 enrich，保存后 learn；App oracle 面板显示 action/policy。

测试通过；验收134/134，门禁279/279。


## 7.110 引擎级预算档与并发锁（2026-11-06 13:51）

```text
引擎新增 --budget-tier low/medium/high
显式 max-tokens/max-minutes 优先
引擎直跑自取 QuestionLock
CLI 外层持锁时 DGTF_OUTER_LOCK=1 跳过
```

验收134/134，门禁280/280。


## 7.111 主动探针执行（2026-11-06 13:56）

```text
DGTFOracle.probe(pack)：从已有 pools/retrieval 取证
choose_fused_with_probe：注入 answers/unknown 后重新决策
route_selector 传递 oracle_action/oracle_probe
```

不再只是 action=probe 标记：有证据时会真实改变输入状态并重算路线。

测试通过；验收134/134，门禁281/281。


## 7.112 探针接入知识库（2026-11-06 13:59）

```text
probe 新来源：dgtf_memory/agent_knowledge.jsonl
来源 = Agent Search/Fetch 沉淀
匹配子问题关键词 → hits
注入 answers/unknown → 重决策
```

测试隔离知识库后通过；验收134/134，门禁282/282。


## 7.113 探针主动刷新（2026-11-06 14:02）

```text
probe(refresh=True, fetcher=...)：无本地证据时先抓新证据
默认 fetcher = agent_bridge.refresh_knowledge_http
抓取后回读 agent_knowledge.jsonl 再注入状态
```

测试用注入 fetcher 验证新证据回读；验收134/134，门禁283/283。

边界：默认 HTTP fetcher 需要 DGTF_API_KEY；本次未真实联网跑。


## 7.114 真实联网探针（2026-11-06 14:04）

```text
query: DeepSeek Harness 是什么？
Search/Fetch → 2 条知识
URL: deepseek.com/harness/ 等
probe hits=2（knowledge）
```

这是真实联网刷新后 probe 回读命中，不再只是注入测试 fetcher。

证据：docs/oracle_probe_live_refresh_latest.json

验收134/134，门禁284/284。


## 7.115 探针改变路线端到端（2026-11-06 14:06）

```text
BigSpiralRunner：attempt1 descend
probe 命中 5 条知识
注入 answers/unknown 后重决策
attempt2 dialectic_ascend
```

这是 runner 端到端证据：probe 不只是命中，而是改变最终路线。

测试通过；验收134/134，门禁285/285。


## 7.116 引擎端到端探针负结果（2026-11-06 14:11）

```text
真实 BigSpiral CLI dry 两次尝试
attempt2: oracle_action=probe, refreshed=true
但 probe n=0，未生成知识文件，路线未改变
```

隔离调用 refresh_knowledge_http 可返回2条，说明是 CLI 集成路径未把结果落库/回读。

未宣称闭环；下一步查 CLI 进程内 fetcher/知识路径。


## 7.117 真实引擎+实时联网probe端到端闭环（2026-11-06 14:18）

```text
问题：如何设计 DeepSeek Harness 的可恢复工作流？
真实 CLI 引擎 2 次 attempt
attempt1 descend
probe 实时 Search/Fetch → 3 条知识
attempt2 ascend（select）
```

修复：默认 fetcher 之前忽略 DGTF_KNOWLEDGE_PATH，写到默认库；现在显式传 path。

证据：docs/probe_engine_real_e2e_latest.json

验收134/134，门禁286/286。


## 7.118 pack内probe审计（2026-11-06 14:19）

```text
enrich_oracle_panel 使用 choose_fused_with_probe(refresh=False)
oracle_panel 写入 probe/{n,applied,error,queries}
不重复联网，只做本地审计
```

测试：无证据时 action=probe、probe.n=0 仍保留审计。验收134/134，门禁287/287。


### 7.118.1 修复 enrich 时机（2026-11-06 14:22）

发现：save_result 开头 enrich 后，引擎后续又覆盖 oracle_panel，导致产物只剩旧字段。

修复：enrich 移到 oracle_panel 赋值之后。

实测新产物字段：selector/subgoal/start_route/solve_stop/task_family/state_family/agreement/action/chosen_family/policy/path/probe/probe_applied/need。

验收134/134，门禁287/287。


## 7.119 App oracle面板探针字段（2026-11-06 14:24）

```text
oracle_panel 显示：selector/need/family/action/policy/probe(n,refreshed)/stop
```

测试通过；验收134/134，门禁288/288。


## 7.120 v2产物报告oracle决策审计（2026-11-06 14:25）

```text
v2报告新增：
decision action/policy/path
probe n/refreshed/applied
```

测试通过；验收134/134，门禁289/289。


## 7.121 A/B/C标签验证基础设施（2026-11-06 14:48）

```text
A: docs/answer_review_pack.csv 20组，标签空
B: docs/external_benchmark_schema.json + validate_labels --benchmark
C: docs/标签与验证协议_v1.md（事实/开放题判据，代理标签边界）
```

统计器：solved=1/partial=0.5/unsolved=0，配对 bootstrap CI/p。

等待人工评分或外部基准填入；验收134/134，门禁291/291。


## 7.122 DSH+Qwen双盲评（2026-11-06 14:58）

```text
评审：deepseek-chat（DSH）+ qwen-plus（Qwen）
范围：20组×2答案=40
一致：22/40（55%）
分歧：18/40，采用保守联合标签
```

配对统计：

| 指标 | 值 |
|---|---:|
| fused solved率 | 0.525 |
| heuristic solved率 | 0.600 |
| diff | -0.075 |
| 95% CI | [-0.25, 0.10] |
| p_le0 | 0.844 |

结论：AI双评审下 fused 不优于 heuristic；且这不是人类/外部真值。

证据：docs/joint_label_review_latest.json、docs/answer_review_pack_joint.csv、docs/label_validation_latest.json

验收134/134，门禁292/292。


## 7.123 输出流失诊断（2026-11-06 16:23）

```text
20组真实案例：
过程文本均值 3793 字
最终文本均值 1328 字
保留率 35.5%
子问题关键词覆盖 40.6%
```

这量化了“过程好、输出差”：输出层只承接了约三分之一过程内容，且只覆盖四成子问题。

证据：docs/output_loss_diagnosis_latest.json

验收134/134，门禁293/293。


## 7.124 输出装配器自动化任务（2026-11-06 16:29）

```text
M0 诊断基线 done
M1 装配器v1离线 pending
M2 引擎接入 pending
M3 20题A/B pending
M4 人工10题 pending
```

基线：3793→1328字，保留35.5%，子问题覆盖40.6%。

验收134/134，门禁294/294。


## 7.125 M1输出装配器离线结果（2026-11-06 16:33）

```text
current retention 0.355 / coverage 0.396
assembled retention 1.003 / coverage 0.524
```

结论：保留率达标，子问题覆盖未达到0.70目标。按任务规则 M2 暂缓，不接入引擎。

证据：docs/output_assembly_eval_latest.json

验收134/134，门禁295/295。


## 7.126 M1.5覆盖上限（2026-11-06 16:36）

```text
process coverage 0.418
assembled coverage 0.528
retention 1.214
```

结论：纯抽取装配的覆盖上限约52.8%，70%目标不可达；需要新增综合/证据，M2阻塞。验收134/134，门禁295/295。


## 7.127 A+B综合补齐负结果（2026-11-06 16:51）

```text
90个未覆盖子问题 → 90个AI综合答案；20例有外部证据
问题标签计入覆盖97.6%
答案本体覆盖仅27.1%
```

结论：综合答案大量只是复述/无依据，不接受；M2继续阻塞。验收134/134，门禁296/296。
