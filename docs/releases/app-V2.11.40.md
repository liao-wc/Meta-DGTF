# App V2.11.40 发布说明

日期：2026-11-13
主题：统一会话时间线预热 + 运行历史

## 改动

- **时间线启动预热**（`dgtf_app/server.py`）：App 启动后台线程预热统一时间线，首次打开统一视图不再等待 DSH/子会话事件聚合。
- **缓存优先 + 后台刷新**：时间线 2 秒内直接返回；过期时先返回旧快照，后台线程重建，避免阻塞 1.5s 轮询。
- **统一运行历史**：`super_agent_unified_control.json` 保留最近 50 条运行，`/api/super_agent/unified/status` 返回 `recent_runs`（最近 12 条）；时间线展示最近 8 条历史统一运行。
- 版本号 2.11.39 → 2.11.40，缓存标记 `2.11.40-unified-agg4`。

## 验证

- 预热后时间线连续调用：0.02s / 0.02s / 0.03s。
- 时间线验收：事件 174，来源含 unified/local/dsh/dsh_child/team/four_loop，缓存快，事件 id 唯一。
- 运行历史实测：最近 3 条 run 正确返回。
- 派发去重仍通过（same run id / deduped=true）。
