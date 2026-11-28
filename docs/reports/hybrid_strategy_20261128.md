# 混合系统打法落地（2026-11-28）

## 目标

把 deterministic / engine / local / cloud 四条臂统一成一个策略层，
在每次动作前决定选路、回退顺序与停止规则。

## 规则

```text
确定性任务：deterministic → engine → local → cloud
DNT 无证据：engine（先取证）→ deterministic → local → cloud
开放式任务：engine → local → cloud → deterministic
本地不可用：跳过 local；云端不可用：跳过 cloud
停止：evidence_sufficient / evidence_before_write，novelty_patience=2，max_rounds=3
```

## 模块

`dgtf_super_agent/src/dgtf_arch/hybrid_strategy.py`

接入：action_governor.handle 每次动作前记录 hybrid_plan 审计，
并写入 result.meta.hybrid。

## 实测

```text
运行命令：echo HYBRID_OK
mode：deterministic_first
arms：deterministic,engine,local,cloud
first_arm：deterministic
stop：evidence_sufficient
```

## 测试

`dgtf_super_agent/tests/test_hybrid_strategy.py`：5 项
## 自主目标实测（2026-11-28）

```text
目标：运行命令：echo HYBRID_GOAL_OK
status：done，attempts：1
answer：已执行 shell：HYBRID_GOAL_OK
result.meta.hybrid.mode：deterministic_first
result.meta.hybrid.arms：deterministic,engine,local,cloud
first_arm：deterministic
stop：evidence_sufficient
```

说明：混合选路已进入真实自主目标结果，不只是单测。
