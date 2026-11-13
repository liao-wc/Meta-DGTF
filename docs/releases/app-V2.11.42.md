# App V2.11.42 发布说明

日期：2026-11-13
主题：统一任务取消 + 调度队列可观测

## 改动

- **统一取消接口**：新增 `POST /api/super_agent/unified/cancel`，可取消当前 running/queued 的统一运行。
  - local：调用本地任务取消（终止 DSH、释放并发槽位）
  - team：将团队队列行标记 canceled
  - v2：标记 canceled，后台 worker 不覆盖取消状态
  - 重复取消返回 `not_running`
- **统一视图取消按钮**：统一总控新增「取消当前」。
- **调度队列摘要**：时间线持续输出 `scheduler` 事件（local running/queued、team pending、unified running）。
- 新增 `scripts/super_agent_cancel_check.py` 并加入全量验收套件。
- 版本号 2.11.41 → 2.11.42，缓存标记 `2.11.42-unified-agg6`。

## 验证

`super_agent_cancel_check.py` → PASS：
- run sa-5560e88d8c
- cancel ok=true
- final_status=canceled
- 重复取消 ok=false / not_running
- 本地 DSH cancel accepted=true
