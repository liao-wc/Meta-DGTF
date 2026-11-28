# evidence_first 真实触发（2026-11-28）

## 目标

`修复 tools/does_not_exist_ev.py：把「A」替换为「B」`

## 两轮读数

```text
attempt 1：hybrid_mode=deterministic_first，first_arm=deterministic
attempt 2：hybrid_mode=evidence_first，first_arm=engine
```

## 修复

- DNT 上轮读数必须在 action 构建后、执行前注入。
- started 不含历史 result，改用 goal.result.dnt。
- 证据先行优先于确定性：无证据 + DNT undecided/pending → engine 先取证。

## 意义

混合打法的 evidence_first 已在真实失败重试中生效，
不是只存在于单测。