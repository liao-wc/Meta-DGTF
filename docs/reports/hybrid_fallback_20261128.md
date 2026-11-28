# 混合系统本地/云端不可用回退实测（2026-11-28）

## 开关

```text
DGTF_HYBRID_LOCAL_READY=0
DGTF_HYBRID_CLOUD_READY=0
```

## 单测

```text
arms = deterministic, engine
6 passed
```

## 真实 App 进程目标

```text
目标：运行命令：echo FALLBACK_APP_OK
status：done
attempts：1
answer：FALLBACK_APP_OK
mode：deterministic_first
arms：deterministic, engine
first_arm：deterministic
```

## 结论

本机/云端两条外部臂不可用时，deterministic+engine 仍能完成真实任务，
回退链路有效。