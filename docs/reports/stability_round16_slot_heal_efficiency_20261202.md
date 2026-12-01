# 效率修复轮：槽位泄漏根治 + 对话评测 6/6

## 真实事故

- 评测期间所有对话 worker 卡在 Semaphore.acquire，纯对话 30s+ 无结果。
- 根因：本地并发槽位泄漏；waiting_slot 任务长眠 180s。
- 历史 trace：worker_start 后无 chat_direct_enter，全部等待槽位。

## 根治

- 槽位只限制 DSH 重任务；纯对话/本地快路不占槽位。
- 槽位等待 180s→20s，超时明确报错并清理任务键。
- 新增 /api/agent/local/reconcile 强制重置泄漏任务键/槽位。

## 效率实测（单 SA 对话评测）

- pure_chat           2.16s  sa_direct/remote  PASS
- memory_store        1.61s  sa_direct/remote  PASS
- multi_turn_memory   3.77s  sa_direct/remote  PASS
- local_file_title    0.40s  sa_tool/local_fs   PASS
- local_python_exec   0.84s  sa_tool/local_exec PASS
- local_git           1.47s  sa_tool/local_exec PASS
- 评测结果：6/6 PASS，写入 docs/reports/sa_dialogue_eval_latest.json

## 回归

- 对话/编排针对性测试：20 passed。
- fast_gate：42/42 PASS。
- App 2.16.326，health warnings=[]。

## 效率工作方式

- 不再每轮跑 20 分钟 acceptance；
- 用 6 案例对话评测 + 针对性测试 + fast_gate 快速验证；
- 合并发布，减少重启。