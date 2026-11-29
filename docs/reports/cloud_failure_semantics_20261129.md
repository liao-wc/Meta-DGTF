# 云端失败语义实测（2026-11-29）

## 1. 缺 Key

```text
配置：DGTF_CLOUD_KEY_ENV=NO_SUCH_KEY_ENV
结果：
  ok=false
  error=RuntimeError: LLM API key missing: NO_SUCH_KEY_ENV
  elapsed_ms=2
```

## 2. 网络不可达

```text
配置：DGTF_CLOUD_BASE_URL=http://127.0.0.1:9
      有效 DEEPSEEK_API_KEY
      DGTF_PLANNER_TIMEOUT=5
结果：
  ok=false
  error=URLError: [WinError 10061] 目标计算机积极拒绝
  elapsed_ms=2247
```

## 结论
```text
云端不可用时会快速返回失败，
不会把 tick 卡死，也不会伪造规划结果；
由上层按 DNT fail-closed 记录失败。
```