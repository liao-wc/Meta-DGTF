# AGI 生态闭环 · 第 43 轮：App 自动路由到工具循环

## 1) 自动路由

- App 聊天本地任务无命中时：
  - 只读/分析问题（为什么/是什么/比较/查看/分析…）
  - 且不含写操作（写/实现/修改/删除/运行/发布…）
  - 自动走 agent_loop；
- 显式 /loop、@loop、通用代理 强制走 loop；
- 写操作继续本地工具或 DSH；
- 配置 dgtf_memory/agent_loop_auto.json enabled=true。

## 2) 会话

- agent loop session_id = App local_sid；
- 多轮记忆沿用；
- 路由结果写回 App 会话历史（executor=agent_loop）。

## 3) 状态

```text
APP 2.16.421
warnings=[]
pending=0
余额 ¥10.19
```

## 4) 已验证

- tool loop 33/33；
- 多轮 session 两轮上下文；
- /api/agent/loop 正常。

## 下一步

- App 聊天真实只读问题 HTTP 回归；
- 长任务状态/断点续跑；
- 外部 benchmark 子集。