# AGI 生态闭环 · 第 42 轮：多轮记忆与 Agent 会话

## 1) 多轮记忆

- agent_loop session_id；
- dgtf_memory/agent_loop_sessions/<sid>.json；
- 保留最近 30 轮；
- 历史消息注入下一次规划。

## 2) App 会话入口

```text
/api/agent/loop?q=...&session=<id>
```

## 3) 工具错误恢复

- LLM 调用失败重试一次；
- 未知工具/工具失败要求重新规划；
- 安全工具 allowlist。

## 实测

```text
D1 ok 2 steps
D2 ok 2 steps，回答包含 89.9
第二轮结合上一轮上下文解释组合分
```

## 状态

```text
APP 2.16.420
warnings=[]
pending=0
余额 ¥10.35
```

## 评测

```text
loop 33/33（内部集）
```

## 下一步

- App 聊天自动路由到 loop；
- 长任务状态；
- 外部 benchmark 子集。