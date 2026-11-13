# App V2.11.38 发布说明

日期：2026-11-13
主题：统一会话时间线去重 + 派发防重复

## 改动

- **时间线事件去重**（`dgtf_app/server.py`）：统一运行与本地历史对同一任务/输出重复登记时，按类型/标题/详情/时间去重，并给每条事件稳定 id。
- **团队/四闭环输出入时间线**：补充 DSH 子会话统一输出、四闭环最终输出。
- **统一派发防重复**：同一任务在 running/queued 状态下 15 秒内重复提交，直接复用已有 run（返回 `deduped=true`），避免重复排队与重复执行。
- **验收脚本**：新增 `scripts/super_agent_timeline_check.py`，校验多来源汇聚、事件 id 唯一、缓存命中与同任务去重；加入全量验收套件。

## 验证

- 时间线：138 条事件，来源 unified/local/dsh/team/four_loop，类型含 thinking/tool/result/output/status/task/session。
- 事件 id 唯一：true。
- 首次调用 7.45s，第二次 0.02s（缓存命中）。
- 同任务连续提交：run id 相同，`deduped=true`。
- `node --check app.js` PASS。
