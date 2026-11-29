# 云端臂与混合云规划实机验证（Round 81，2026-11-29）

## 混合链状态
```text
mode：hybrid
llama（8080）：ok，qwen3.6-35b-a3b
forge（8081）：ok，qwen3:4b-instruct-cpu 等
shim（8773）：down（本地 LLM shim 未起）
cloud：可用（DEEPSEEK_API_KEY 有效）
```

## 直连云端
```text
model：deepseek-chat
prompt_tokens：49
completion_tokens：10
total_tokens：59
answer：{"status":"CLOUD_ARM_OK"}
```

## 云端规划臂
```text
plan_action(prefer_cloud=True)：
  arm：cloud
  model：deepseek-chat
  prompt_tokens：1179
  completion_tokens：56
  total_tokens：1235
  proposal：shell 读取文件时间
```

## 复现
```text
python scripts/cloud_arm_verify.py
输出：direct_model=deepseek-chat，direct_tokens=59，
      plan_arm=cloud，plan_model=deepseek-chat，plan_tokens=1235
结果：ok=true
```

## 说明
```text
之前的 400 不是云端不可用：
  测试 prompt 未包含 json，json_mode 拒绝；
  合规 prompt 后立即成功。
本地 8773 shim 未起不影响 hybrid 的云端臂；
云端调用失败时仍会按策略回退本地臂。
```