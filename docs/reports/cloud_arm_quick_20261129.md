# 云端臂进入常态验收 + 8773 可选说明（Round 82，2026-11-29）

## 变更
```text
scripts/mcp_acceptance_suite.py 新增 cloud_arm 项：
  运行 scripts/cloud_arm_verify.py
  检查 deepseek-chat 直连 usage>0
  检查 plan_action arm=cloud 且 usage>0

因此 quick → mcp-acceptance-suite → cloud_arm 常态执行。
```

## 当前读数
```text
direct_model=deepseek-chat，direct_tokens=59
plan_arm=cloud，plan_model=deepseek-chat，plan_tokens≈1235
cloud_arm ok=true
```

## 8773 shim
```text
本地 LLM shim（8773）不是本轮必需：
  hybrid 策略下 llama/forge/cloud 可用；
  shim 未起只影响“本地 shim 直连”这一路，
  不影响云端臂，也不应判 FAIL。

验收里保持可见（down），但不阻断。
```

## 意义
```text
云端能力从“一次性验证”变成“每次套件都验”，
后续任何云端 key/网络/模型退化都会在 quick 阶段暴露。
```