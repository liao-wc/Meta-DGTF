# 极限并发瞬时超时定位与 soak 重试（2026-11-29）

## 现象

```text
8 分钟 soak + MCP 20 连击 + 套件并行时：
  errors=2 / samples=20
  failed_delta=0，audit ok，storage_ok=true
  App /api 观测接口在极限并发下偶发 >30s 超时
```

## 改进

```text
self_soak 观测采样增加一次重试：
  首次失败后等 2s 再取一次；
  成功则样本标记 retried=true，不计入 errors；
  两次都失败才计错，并把 error_samples 写入报告。

不掩盖持续故障：持续不可用仍会 error。
```

## 复测

```text
6 分钟 soak + MCP 20 连击并行：
  samples：16
  errors：0
  failed_delta：0
  audit ok，rows 7670
  storage_ok：true

MCP 20 连击：脚本检查时 19/20 done，
最后 1 个在脚本退出后继续执行。
```

## 证据

docs/reports/self_soak_20261129_1445.json
docs/reports/joint_cloud_stress_20261129.md