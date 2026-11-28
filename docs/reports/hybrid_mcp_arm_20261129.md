# 混合系统 MCP 臂（2026-11-29）

## 新增

```text
hybrid_strategy.ARMS.mcp = MCP 工具（桌面/应用/互联网）
所有模式 arms 均包含 mcp：
  deterministic_first / evidence_first / local_first / engine_first
```

## 真实目标读数

```text
目标：运行命令：echo HYBRID_GOAL_OK
status：done，attempts：2
hybrid arms：deterministic, engine, mcp, local, cloud
first_arm：deterministic
```

## 测试

```text
test_mcp_arm_available PASS
hybrid strategy tests：17 passed
```