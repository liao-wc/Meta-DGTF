# Meta-DGTF 道生三阶模型 · 完整架构图（修正版）

版本：2026-11-07
修正点：审计层在产物层之前；输出调度层独立；发布后验收与发布前审计分开。
验收：134/134 PASS
门禁：294/294 PASS

## 1. 完整架构图

```mermaid
flowchart TB
  subgraph L0[0 哲学层]
    DAO[道：不可完全符号化]
    KEDAO[可道之道：模型只是近似]
  end

  subgraph L1[1 符号与方法层]
    SYM[0 / 1 / ing / & / all]
    ROUTE[descend / ascend / dialectic]
    SPIRAL[小螺旋 + 大螺旋]
    STOP[checkpoint / paused / resume / stop]
  end

  subgraph L2[2 交互层]
    UI[Web GUI / app.js]
    API[server.py / API]
    CLI[run_big_spiral_cli.py]
  end

  subgraph L3[3 编排层]
    BSR[BigSpiralRunner]
    RS[route_selector]
    MS[meta_strategy / goal_directed]
  end

  subgraph L4[4 oracle 决策层]
    OR[dgtf_oracle]
    OS[oracle_sources]
    OC[online calibration]
    AP[active probe]
  end

  subgraph L5[5 引擎层]
    ENG[Meta-DGTF-V2.3.1]
    LSM[LayerScheduler / LayerStateMachine]
    JS[JumpStack / state_jumps]
    SC[solve_contract]
    CK[ckpt_binding / resume]
    EB[engine_bridge]
  end

  subgraph L6[6 输出调度层]
    COLLECT[collect]
    SELECT[select]
    SYNTH[synthesize]
    CONSTRAIN[constrain]
    VERIFY[verify]
    RENDER[render]
    STAGE[staging: 待发布产物]
  end

  subgraph L7[7 发布前审计层（五段）]
    A1[输入前]
    A2[输入后]
    A3[运行中]
    A4[输出前]
    A5[输出后（staged 产物）]
    PASS[通过]
    BLOCK[阻止/标 partial]
  end

  subgraph L8[8 产物发布层]
    MD[.md v2 报告]
    LEG[.legacy.md]
    PACK[.packed.json]
    CKPT[_run_ckpt/*.json]
    AUD[.audit.json]
  end

  subgraph L9[9 发布后验收层]
    ACC[acceptance_dgtf_soul]
    GATE[fidelity_gate]
    CLAIM[claims_audit]
  end

  subgraph L10[10 外部验证层]
    HUMAN[人类签署]
    LABEL[外部任务成功标签]
    TRUTH[真 oracle 优越性]
  end

  DAO --> KEDAO --> SYM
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
  COLLECT --> SELECT --> SYNTH --> CONSTRAIN --> VERIFY --> RENDER --> STAGE
  STAGE --> L7
  ENG --> L7
  L7 --> PASS
  L7 --> BLOCK
  PASS --> MD
  PASS --> LEG
  PASS --> PACK
  PASS --> AUD
  ENG --> CKPT
  BLOCK -. 不发布正式产物 .-> L9
  MD --> ACC
  PACK --> GATE
  GATE --> CLAIM
  ACC --> HUMAN
  GATE --> LABEL
  LABEL --> TRUTH
```

## 2. 关键顺序

```text
问题
→ 交互
→ 编排
→ oracle
→ 引擎
→ 输出调度
→ 待发布产物 staging
→ 五段审计
→ 通过：发布产物
→ 发布后验收门禁
→ 外部验证
```

明确：

```text
审计层在产物层之前
发布后只有验收门禁，不是发布前审计
```

## 3. 五段审计位置

| 审计段 | 位置 | 检查 |
|---|---|---|
| 输入前 | 引擎运行前 | 问题/路线/预算合法性 |
| 输入后 | 输入解析后 | 规范化/计划/子问题/config |
| 运行中 | 引擎执行中 | executed/rounds/stop/JumpStack |
| 输出前 | 渲染前 | answer/ready/契约/oracle/证据 |
| 输出后 | staged 产物发布前 | md/packed/JSON/provenance/action |

## 4. 各层职责

### 0 哲学层

```text
道不可完全符号化
模型只是可道之道
不把模型当教条
```

### 1 符号与方法层

```text
0 / 1 / ing / & / all
四路线
两级螺旋
checkpoint / paused / resume / stop
```

### 2 交互层

```text
提问 / 任务 / 暂停 / 恢复 / 读数
```

### 3 编排层

```text
大螺旋选路 / 换路 / resume
```

### 4 oracle 决策层

```text
need → family
任务需求 + 当前状态 → layer/path/policy
probe 取证后重决策
```

### 5 引擎层

```text
四层执行
父子帧
停止契约
ckpt 保存/恢复
engine_bridge
```

### 6 输出调度层

```text
collect / select / synthesize / constrain / verify / render / staging
```

当前状态：设计完成，独立实现未完成。

### 7 发布前审计层

```text
五段审计
通过才发布
失败阻止/标 partial
```

当前状态：五段检查已实现；staged publication 尚未完全实现。

### 8 产物发布层

```text
md / legacy / packed / ckpt / audit 侧车
```

### 9 发布后验收层

```text
acceptance / fidelity_gate / claims
```

### 10 外部验证层

```text
人类签署 / 外部标签 / 真 oracle 优越性
```

## 5. 当前实现状态

```text
0-5：实现完成
6 输出调度：设计完成，实现未完成
7 五段审计：检查完成；staged publication 未完成
8 产物发布：实现完成
9 发布后验收：实现完成
10 外部验证：未完成
```

## 6. 当前真实差距

```text
理想：staging → audit → publish
当前：save_result → 先写 md/packed → 再写 post-output audit 侧车
```

所以：

```text
架构顺序：审计 → 产物
当前实现：产物 → 后审计侧车
差距：缺 staged publication
```

## 7. 一句话

```text
架构 = 道 → 方法 → 交互 → 编排 → oracle
→ 引擎 → 输出调度 → 发布前五段审计
→ 产物发布 → 发布后验收 → 外部验证
```


## 8. 阶段1实现状态

```text
publication.py：staging→audit→publish/block
已测试
未接 save_result：当前仍先写 outputs 再审计
```


## 9. 阶段2实现状态

```text
staged publication 已接 save_result
先写 staging，审计通过后移动正式产物
```


## 10. 阶段3实现状态

```text
output_scheduler：collect/select/synthesize/constrain/verify/render
输出到 pack.output_schedule
当前影子模式：不替换 md 主输出
```


## 11. 阶段4实现状态

```text
output_scheduler 影子对比：retention110.1% coverage53.3%
优于当前v2输出，但覆盖<70%
未正式切换，仍影子
```


## 12. 阶段5实现状态

```text
调度输出双盲评：current3/10 solved，schedule0/10
调度输出不优，不正式切换
```


## 13. 阶段6实现状态

```text
输出调度：冻结为 shadow/off
正式输出：v2 渲染
不因结构指标提升而切换
```


## 14. 阶段8实现状态

```text
v2主答案保留
调度层证据/不确定性/动作作为补充段
不替换主答案
```


## 15. 阶段9实现状态

```text
调度补充同步：v2报告 / pack.output_schedule / App route item
主答案不变
```


## 16. 阶段10实现状态

```text
输出模式骨架：shadow/full/lean/hybrid/replace
全量拼接与替换v2均保留
默认shadow，不激活替换
```


## 17. 阶段11实现状态

```text
默认输出模式：hybrid（直接应用，非影子）
full/replace：保留可切换
版本：2.4.0
```


## 18. 阶段12实现状态

```text
hybrid 默认直接应用
replace/full 真实替换 v2
三模式均走 staging + 审计
```


## 19. 阶段15实现状态

```text
外部验证：AI/规则自动完成
权威：human_signoff最高
当前人类签署0
```


## 20. 阶段16实现状态

```text
外部验证：规则每跑自动 + AI批量 + benchmark适配器
人类签署：保留最高权，未签
```


## 21. 版本一致性

```text
App：2.4.0
引擎：2.4.0
```
