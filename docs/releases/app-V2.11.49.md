# App V2.11.49 发布说明

日期：2026-11-13
主题：并发槽位泄漏自愈

## 改动

- **槽位泄漏检测**（`dgtf_app/server.py` watchdog）：
  - 任务进入 `waiting_slot` 超过 8 秒；
  - 同时活跃非等待任务数小于并发上限；
  - 判定槽位泄漏，释放 `max_concurrent - active` 个槽位唤醒等待 worker；
  - 记录 action `local_slots_release:N` 与问题 `local_slots_leaked`。
- 解决取消任务后偶发 worker 卡在 DSH RPC、导致重试任务长期 `waiting_slot` 的问题。
- 版本号 2.11.48 → 2.11.49，缓存标记 `2.11.49-slots`。

## 验证

- 重试验收由失败变为 PASS：
  - old_id sa-d9c677c009
  - new_id sa-848ae20a20
  - retry_of 正确
  - final_status done
