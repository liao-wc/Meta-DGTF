# Meta-DGTF 道生三阶模型 · 整体架构图

版本：Current-20261106
引擎：Meta-DGTF-V2.3.1
App：2.3.15

## 1. 分层总图

```mermaid
flowchart TB
  subgraph L1[交互层]
    UI[Web GUI / app.js]
    API[server.py / API]
    CLI[run_big_spiral_cli.py]
  end

  subgraph L2[编排层]
    BSR[BigSpiralRunner]
    RS[route_selector]
    MS[meta_strategy / goal_directed]
  end

  subgraph L3[引擎层]
    ENG[Meta-DGTF-V2.3.1]
    LSM[LayerScheduler / LayerStateMachine]
    JS[JumpStack / state_jumps]
    SC[solve_contract / stop decision]
    CK[ckpt_binding / resume]
    EB[engine_bridge]
  end

  subgraph L4[oracle与证据层]
    OR[dgtf_oracle]
    OS[oracle_sources]
    OC[online calibration]
    AP[active probe]
    KB[agent_bridge / knowledge]
  end

  subgraph L5[产物与状态]
    OUT[outputs md / packed / legacy]
    CKPT[outputs/_run_ckpt]
    MEM[EML / memory / claims]
  end

  subgraph L6[验收与审计]
    TEST[test_* scripts]
    ACC[acceptance_dgtf_soul]
    FG[fidelity_gate]
    CL[claims_ledger]
  end

  EXT[外部：LLM API / Search / Fetch / Qwen / 人类]

  UI --> API
  API --> CLI
  API --> ENG
  CLI --> BSR
  BSR --> RS
  BSR --> MS
  BSR --> ENG
  RS --> OR
  EB --> OR
  OR --> OS
  OR --> OC
  OR --> AP
  AP --> KB
  AP --> EXT
  KB --> OR
  ENG --> LSM
  LSM --> JS
  LSM --> SC
  ENG --> CK
  ENG --> EB
  ENG --> OUT
  ENG --> CKPT
  ENG --> MEM
  UI --> OUT
  TEST --> ACC
  ACC --> FG
  FG --> CL
  EXT --> ENG
  EXT --> ACC
```

## 2. 运行主链

```text
用户问题
  ↓
Web GUI / CLI
  ↓
BigSpiralRunner（大螺旋编排）
  ├─ 第一次：固定候选路线
  ├─ 检查点/paused：同路线 resume 或换路
  └─ 第二次起：route_selector 选路
        ↓
     dgtf_oracle
       ├─ 任务 need
       ├─ 当前状态
       ├─ 来源融合/在线校准
       └─ probe：证据不足时先取证
  ↓
引擎 Meta-DGTF-V2.3.1
  ├─ LayerScheduler：层/圈/跳转
  ├─ JumpStack：父子帧/回返
  ├─ solve_contract：停/继续/resume
  ├─ ckpt：paused 保存/恢复
  └─ engine_bridge：oracle 审计/预算/学习
  ↓
产物
  ├─ .md（v2 主报告）
  ├─ .legacy.md（旧版全文）
  ├─ .packed.json（权威结构化字段）
  └─ _run_ckpt/*.json（暂停/恢复）
  ↓
验收
  ├─ acceptance_dgtf_soul
  ├─ fidelity_gate
  └─ claims_ledger
```

## 3. 引擎内部结构

```text
Meta-DGTF-V2.3.1
├─ Input / 问题解析
├─ 四层状态：0 / 1 / both / all
├─ ing：过程状态
├─ 小螺旋：层内多圈、目标完成即停
├─ 大螺旋：外层选路、换路、resume
├─ 路线：descend / ascend / dialectic_*
├─ 契约：zero / one / both_argument / all_closure
├─ 停止：solve_decision
├─ 审计：decision_trace / layer_scheduler / provenance
├─ 报告：report_v2 / view_metadata
└─ 集成桥：engine_bridge
```

## 4. oracle 结构

```text
dgtf_oracle
├─ infer()：问题/子问题 → need
├─ infer_fused()：question + decidability + runtime
├─ choose_fused()：任务需求 + 当前状态
├─ choose_jump()：任意层 + path + policy
├─ probe()：pools / retrieval / knowledge / refresh
├─ observe_result()：收敛弱反馈 → 权重
└─ oracle_panel：selector / need / action / policy / path / probe

来源：
  problem_subgoals
  decidability
  runtime_state
  agent_knowledge

校准：
  online weights
  trust gate（低可靠来源排除）
  3 次观测门槛
```

## 5. 产物与审计链

```text
.md（v2）
  → 同名 .legacy.md（旧版全文）
  → 同名 .packed.json（权威结构化字段）
  → provenance（engine/git）
  → fidelity_gate / acceptance

paused：
  pack.paused=true
  → task.status=paused
  → _run_ckpt/<id>.json
  → resume
  → 恢复 layer_scheduler/jump_stack
```

## 6. 当前架构边界

```text
已闭环：
  引擎调度 / ckpt / JumpStack
  任意层+path+policy
  oracle 决策审计
  probe 真实联网取证
  并发锁 / 预算档
  paused→resume
  产物审计 / App 面板 / v2 报告

未闭环：
  真实任务成功标签
  oracle 优越性证明
  人类签署
```

## 7. 一句话

```text
交互层发起问题
→ 编排层选路/换路
→ 引擎层递归执行四层
→ oracle 层判断需求并取证
→ 产物层留下 md/packed/ckpt
→ 审计层验证可追溯性
```


## 8. 输出调度层（补充）

```text
引擎过程内容
→ 输出调度层：collect / select / synthesize / constrain / verify / render / dispatch / audit
→ 最终 md / packed / App / 归档
```

说明：

```text
当前 report_v2 只是渲染层
没有独立的输出调度/综合层
这是“过程好、输出差”的架构原因
```


## 9. 审计层三段

```text
运行中：trace / rounds / stop / jump_stack
输出前：answer / ready / contracts / oracle audit / evidence
输出后：md / packed / provenance / oracle action / 侧车
```


## 10. 审计层五段

```text
输入前 → 输入后 → 运行中 → 输出前 → 输出后
```


## 11. 顺序修正

```text
输出调度 → 审计 → 产物发布 → 外部验证
```

当前 post-output 审计实际在落盘后写侧车，属于实现差距。
