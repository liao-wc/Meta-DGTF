# App V2.11.122 发布说明

日期：2026-11-13
主题：线上团队不同答案综合验收

## 改动

- 新增 scripts/super_agent_team_aggregation_check.py；
- 真实团队任务：架构/测试/发布三个角度不同答案；
- 子会话超时 120s → 300s，可通过 DGTF_TEAM_CHILD_TIMEOUT 配置；
- watchdog 增加：
  - closed_loop_queue_ensure；
  - 陈旧 submitting 队列回收（180s 阈值）；
- 修复 watchdog 对 _LOCAL_CHAT_SLOTS 的 UnboundLocalError（global 声明）。

## 验证结果

线上团队综合：

children_done = 3
elapsed_s = 183.0
status = done
llm_source = super_agent_key
source_count = 3

输出包含：

- 架构角度结论；
- 测试角度结论；
- 发布角度结论；
- 统一结论。

此前全量 15 套后台验收 15/15 PASS。

版本号 2.11.121 → 2.11.122，缓存标记 2.11.122-team-online。
