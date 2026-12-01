# 第9轮：对话质量门与 DSH 通道调度

## 真实问题

1. 纯对话仍慢：async 先创建 DSH 会话，冷启动 ~20s。
2. 工具任务偶发 dsh_rpc_busy：状态轮询持续抢占单通道。
3. direct 返回缺少质量判断：空答/错误串/回声可能被当答案。

## 修复

- 纯对话跳过 DSH bind；直连失败才在 worker 内解析 DSH 升级。
- 质量门 answer_quality：空答、太短、错误串、题目回声、重复文本判无效。
- remote 首次无效自动重试一次；仍无效走本地/DSH。
- 提交即标记 sa_direct，UI 显示「SA 直连 remote 并行中」。
- DSH 优先级闸门：prompt 等待时状态轮询让路；priority 等锁25s。

## 真实证据

- 纯对话 E2E：
  executor=sa_direct，backend=remote，remote worker 717ms，
  端到端 2.1s；质量=ok。
- 工具任务 E2E：
  「读取 README.md 第一行标题」→ executor=dsh，65s，
  结果 Meta-DGTF-道生三阶模型（正确）。
- SA 全套：899 passed / 1 skipped / 0 failed。
- fast_gate：42/42 PASS。
- App 2.16.310，health warnings=[]，余额 ¥21.79。

## 下一步

- 语义级答非所问检测（关键词/实体覆盖）。
- 工具任务失败自动重试与结果校验（读回验证）。
- 多 worker 竞速投票与成本上限。