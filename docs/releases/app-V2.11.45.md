# App V2.11.45 发布说明

日期：2026-11-13
主题：统一任务重试

## 改动

- **统一重试接口**：新增 `POST /api/super_agent/unified/retry`，重新提交最近一次非运行中的统一任务。
  - 使用原 task / mode / priority；
  - 新 run 记录 `retry_of=<旧 run id>`；
  - 运行中/排队中拒绝重复重试。
- **统一视图重试按钮**：统一总控新增「重试」，可直接重新提交失败/取消的任务。
- 新增 `scripts/super_agent_retry_check.py` 并加入验收套件 `unified_retry`。
- 版本号 2.11.44 → 2.11.45，缓存标记 `2.11.45-retry`。

## 验证

重试验收 PASS：
- old_id: sa-974d270e10（先取消）
- new_id: sa-98506c451b
- retry_of: sa-974d270e10
- final_status: done
- final: 重试验收通过
