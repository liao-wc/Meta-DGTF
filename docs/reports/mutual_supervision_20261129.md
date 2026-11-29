# 双向监督：Agent 与 SA 后端互相校验（2026-11-29）

## 设计
```text
dgtf_memory/mutual.key：本地 HMAC 密钥（首次自动生成）
dgtf_memory/mutual/backend_checkin.json：后端签名回执
dgtf_memory/mutual/agent_checkin.json：Agent 签名回执
```

## Agent → 后端
```text
scripts/mutual_checkin.py 检查：
  App health
  autonomy state
  audit 哈希链
  playbook 预检统计
  daemon heartbeat
  backend 签名回执
然后写 agent 签名回执；任一失败则整体失败。
```

## 后端 → Agent
```text
guard-only daemon 每轮：
  验证 agent_checkin 的 HMAC、时效、agent_id
  校验 backend_ok/checks
  写 backend_checkin 签名回执
  把 agent_supervision 写入 guardian_heartbeat
```

## 篡改实测
```text
篡改 agent_checkin.agent_id 但不重签：
  guard 下一轮 agent_supervision.ok=false
  error=bad_signature:agent
  agent_id=tampered_agent
随后重新 mutual_checkin：
  agent_supervision.ok=true
  error=""
```

## 当前读数
```text
agent_checkin：ok=true
backend_checkin：签名有效，backend.ok=true
guard_calls：agent_supervision ok=true，age≈19s
audit rows：11006，broken=[]
daemon ticks：310，age 6.3s
```

## 边界
```text
本地 HMAC 能发现丢失/损坏/伪造文件；
不是密码学上防同权限恶意进程（同用户可读 key）。
真正对抗需管理员隔离密钥/硬件密钥。
```