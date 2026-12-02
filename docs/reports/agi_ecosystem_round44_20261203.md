# AGI 生态闭环 · 第 44 轮：App 路由回归 + Agent 可观测性

## 1) App HTTP 回归

真实 App 聊天：

```text
text: 为什么 auto-agi-demo 和 deliver-fullstack-demo3 的分数不同？请分析
→ 本地任务未命中
→ agent_loop 自动路由
→ executor=agent_loop，1 step
→ 正确解释 failed_tasks / unsigned 差异
```

## 2) Agent 可观测性工具

新增：

- system_status：版本/健康/余额/pending；
- eval_status：最近评测分数；
- agent_sessions：最近会话记忆。

## 3) 会话记忆端点

```text
/api/agent/loop/sessions
```

实测 3 个会话：

```text
t1 turns=2
sess-demo turns=2
http-reg-2 turns=1
```

## 4) 状态

```text
APP 2.16.422
warnings=[]
pending=0
余额 ¥9.88
```

## 下一步

- 外部 benchmark 子集；
- 长任务断点续跑；
- 工具错误恢复回归。