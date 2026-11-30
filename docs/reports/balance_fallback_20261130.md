# 余额兜底与云端→本地切换验收（2026-11-30）

## 背景
```text
local_first 成为默认后，旧的 balanced 顺序断言失效：
  owed:workbuddy_is_first
  funded:remote_chain_first
```

## 修复
```text
余额测试显式传 budget_mode=balanced，
独立验证 remote 余额语义，不依赖当前默认 local_first。
```

## 结果
```text
test_remote_balance：15 pass / 0 fail
test_native_balance_fallback：15 pass / 0 fail

覆盖：
  欠费 → remote 不在链中
  有钱 → remote 在 balanced 链首
  TTL 缓存计数
  未知余额不误杀
  变异体识别错误策略
```

## 结论
```text
云端余额不足时，chain 会剔除 remote，
本地后端继续兜底；判据有测试牙齿。
```