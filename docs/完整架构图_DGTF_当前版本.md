# Meta-DGTF 道生三阶模型 · 完整架构图

版本：2026-11-07
最新提交：c18aad5
工作区：以 git status 为准
验收：134/134 PASS
门禁：294/294 PASS

## 1. 完整分层图

```mermaid
flowchart TB
  subgraph P0[0 哲学层]
    DAO[道：不可完全符号化]
    KEDAO[可道之道：模型只是近似]
  end

  subgraph P1[1 符号与方法层]
    SYM[0 / 1 / ing / & / all]
    ROUTE[descend / ascend / dialectic]
    SPIRAL[小螺旋 + 大螺旋]
    STOP[checkpoint / paused / resume / stop]
  end

  subgraph P2[2 交互层]
    UI[Web GUI / app.js]
    API[server.py / API]
    CLI[run_big_spiral_cli.py]
  end

  subgraph P3[3 编排层]
    BSR[BigSpiralRunner]
    RS[route_selector]
    MS[meta_strategy / goal_directed]
  end

  subgraph P4[4 oracle 决策层]
    OR[dgtf_oracle]
    OS[oracle_sources]
    OC[online calibration]
    AP[active probe]
  end

  subgraph P5[5 引擎层]
    ENG[Meta-DGTF-V2.3.1]
    LSM[LayerScheduler / LayerStateMachine]
    JS[JumpStack / state_jumps]
    SC[solve_contract]
    CK[ckpt_binding / resume]
    EB[engine_bridge]
  end

  subgraph P6[6 输出调度层]
    COLLECT[collect]
    SELECT[select]
    SYNTH[synthesize]
    CONSTRAIN[constrain]
    VERIFY[verify]
    RENDER[render]
    DISPATCH[dispatch]
  end

  subgraph P7[7 产物层]
    MD[.md / v2 报告]
    LEG[.legacy.md]
    PACK[.packed.json]
    CKPT[_run_ckpt/*.json]
    AUD[.audit.json]
  end

  subgraph P8[8 审计层]
    A1[输入前]
    A2[输入后]
    A3[运行中]
    A4[输出前]
    A5[输出后]
    GATE[acceptance / fidelity_gate / claims]
  end

  subgraph P9[9 外部验证层]
    HUMAN[人类签署]
    LABEL[外部任务成功标签]
    TRUTH[真 oracle 优越性]
  end

  DAO --> KEDAO
  KEDAO --> SYM
  SYM --> ROUTE --> SPIRAL --> STOP
  UI --> API --> CLI
  API --> BSR
  CLI --> BSR
  BSR --> RS
  BSR --> MS
  RS --> OR
  EB --> OR
  OR --> OS
  OR --> OC
  OR --> AP
  BSR --> ENG
  ENG --> LSM
  LSM --> JS
  LSM --> SC
  ENG --> CK
  ENG --> EB
  ENG --> COLLECT
  COLLECT --> SELECT --> SYNTH --> CONSTRAIN --> VERIFY --> RENDER --> DISPATCH
  DISPATCH --> MD
  DISPATCH --> LEG
  DISPATCH --> PACK
  ENG --> CKPT
  ENG --> AUD
  A1 --> A2 --> A3 --> A4 --> A5
  A5 --> GATE
  MD --> GATE
  PACK --> GATE
  GATE --> HUMAN
  GATE --> LABEL
  LABEL --> TRUTH
```

## 2. 自上而下说明

### 0 哲学层

```text
道不可完全符号化
模型只是可道之道
模型不能僵化为教条
```

### 1 符号与方法层

```text
0 空无/未知/潜能
1 确定/结构/存在
ing 进行/生成/变化
& 张力/矛盾并存
all 全息整合/收敛
```

方法：

```text
四路线
两级螺旋
checkpoint / paused / resume / stop
```

### 2 交互层

```text
Web GUI / App API / CLI
提问、任务、暂停、恢复、读数
```

### 3 编排层

```text
大螺旋编排
选路 / 换路 / resume
heuristic / portfolio / oracle
```

### 4 oracle 决策层

```text
问题/子问题 → need
任务需求 + 当前状态 → family
任意层 + path + policy
probe 取证后重决策
在线权重 / 可信门控
```

### 5 引擎层

```text
四层执行
LayerScheduler
JumpStack 父子帧
solve_contract
ckpt 保存/恢复
engine_bridge
```

### 6 输出调度层

```text
collect 过程材料
select 选主答案
synthesize 综合
constrain 约束
verify 覆盖/证据/契约
render 人读版
dispatch 分派到 md/packed/App
```

当前状态：

```text
设计：完成
实现：未独立实现
当前只有 report_v2 渲染 + save_result 落盘
```

### 7 产物层

```text
.md            v2 主报告
.legacy.md     旧版全文
.packed.json   权威结构化字段
_run_ckpt      暂停/恢复
.audit.json    输出后审计侧车
```

### 8 审计层（五段）

```text
输入前：question/route/budget
输入后：normalized/plan/subquestions/config
运行中：executed/rounds-stop/jump_stack/stop
输出前：answer/ready/closure/oracle/evidence
输出后：md/packed/json/provenance/action
```

门禁：

```text
acceptance_dgtf_soul
fidelity_gate
claims_audit
```

### 9 外部验证层

```text
人类签署
外部任务成功标签
真 oracle 优越性证明
```

当前：未完成。

## 3. 完整运行链

```text
用户问题
→ 交互层
→ 编排层
→ oracle 决策
→ 引擎四层递归
→ 输出调度层
→ md / legacy / packed / audit
→ 五段审计
→ 外部验证
```

## 4. 当前实现状态

```text
哲学/符号/方法：概念完成
交互/编排/引擎/oracle：实现完成
输出调度层：设计完成，实现未完成
产物层：实现完成
审计层五段：实现完成（结构/证据级）
外部验证：未完成
```

## 5. 一句话

```text
完整架构 = 道 → 可道之道 → 三阶/四层
→ 编排 → oracle → 引擎 → 输出调度
→ 产物 → 五段审计 → 外部验证
```

其中：

```text
输出调度层是当前唯一“设计有、实现无”的关键层。
```


## 6. 顺序修正：审计层在产物层之前

```text
引擎 → 输出调度 → 审计（五段） → 产物发布 → 外部验证
```

修正说明：

```text
输入前 / 输入后：在引擎运行前
运行中：在引擎运行中
输出前：在渲染前
输出后：在“待发布产物”上审计，发布前完成
```

当前实现差距：

```text
理想：staged artifacts → audit → publish
当前：save_result 先写 md/packed，再写 .audit.json 侧车
即 post-output 审计目前发生在发布之后
```

结论：

```text
架构顺序应为：审计 → 产物
实现顺序目前是：产物 → 后审计
这是待修的实现差距，不是架构意图。
```
