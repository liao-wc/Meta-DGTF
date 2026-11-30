# App 显式云计算臂验收（2026-11-30）

## 请求
```text
POST /api/super_agent/unified/run
  task=用一句话解释什么是量子纠缠
  backend=cloud
  async=true，dispatch=true
```

## 结果
```text
774ms
ok=true
status=done
backend=cloud
final=量子纠缠是指两个或多个粒子即使相隔遥远，
      其量子状态仍相互关联，测量一个会瞬间影响另一个的状态。
```

## 说明
```text
local_first 默认下，显式 backend=cloud 仍能快速走云臂；
短任务直接云臂，不落审计长链。
```