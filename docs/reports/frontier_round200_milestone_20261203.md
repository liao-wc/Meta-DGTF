# 前沿路线 · 第 158 轮：迭代重试 + 第 200 轮里程碑

## 本轮能力

write_file 锁重试从递归改为迭代包装器：
- _exec_write_file_once 只尝试一次
- _exec_write_file 负责 while + 指数退避 + 重试上限 50
- 消除递归栈风险

回归：backoff 用例 3/3
- 短持锁退避成功
- 内容正确
- 活锁重试耗尽返回 write_locked

## 第 200 轮里程碑（截至 APP 2.16.541）

- 工具：51
- benchmark 汇总行：100
- 真实 SWE-bench Lite：16/16（requests/flask/pytest，离线派生测试）
- Django：15 文件迁移 1/1；6 符号异构迁移 1/1
- 浏览器：多标签 1/1、真实登录/购物车/探测/视觉门控等
- 视觉/grounding：verify/repair/bbox 证据链多项
- 锁：API/清理/审计哈希链/pid 复用/超时/重试/退避/并发/跨进程/崩溃恢复
- 目标：5 步目标、两段阻塞恢复、外部状态保持
- health=[]，pending=0，余额 ¥8.34

## 诚实缺口

- 无官方 SWE-bench harness / OSWorld；SWE 结果不能当官方分
- 不做 P1 全量 benchmark（用户明确要求）
- 浏览器多为本地 fixture，真实站点覆盖有限
- VLM 自校验/证据链仍是文本+结构为主，像素级仅部分
- 锁只约束 agent 自身，外部进程不遵守
- 余额低（¥8.34），后续优先低成本评测