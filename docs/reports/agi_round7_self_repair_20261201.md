# AGI 能力矩阵 — 第7轮：真实缺陷修复与全套测试

## 前沿调研

- donediff：把「测试通过/已提交」等声明与真实退出码/文件/git 状态交叉验证。
- Automated Oversight：失败感知、根因诊断、定向恢复。
- 采用：全套测试作为修复验收，修复前后计数留证。

## 真实失败

- 修复前：875 项中 8 failed。
- 真实产品缺陷（backend_dispatch）：
  1. local_first 合并时按 _order 重排，backup 的 chat 可排在 primary 的 tools 前。
  2. primary 未按 tools 能力排序。
  3. _local_front 把无工具能力的 mission/local_hybrid 强插工具任务链首。
- 其余 4 项为 shim 重构/工具集变更/预算模式未隔离导致的陈旧测试。

## 修复

- local_first 合并改为 primary(_primary_key) 再 backup(_order)。
- 工具任务 primary 增加 tools 能力优先。
- _local_front 只保留 actions/planned_actions/engine。
- test_self_kernel 适配 xiaosa shim 路径。
- test_browser_mcp_goto 期望 tabs_get。
- test_planned_actions 显式 budget_mode=balanced。

## 验证

- 修复证据：
  '帮我写文件并运行测试' → chain=[tools, chat], chosen=tools。
  oracle 工具任务 → engine=agent_loop, chain=[remote, mission]。
- 全套回归：875 passed，1 skipped，0 failed，308.89s。
- 自修复评测产物：docs/reports/self_repair_eval_latest.json。

## 矩阵增量

- self_repair 0.90 → 1.00。
- total 0.955 → 0.961。
- 当前最弱：multi_agent 0.85。