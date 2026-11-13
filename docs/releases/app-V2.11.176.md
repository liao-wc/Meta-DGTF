# App V2.11.176 发布说明

日期：2026-11-14
主题：长期经验记忆

## 改动

新增 dgtf_app/experience.py：

- 完成/失败 run 写入：

  dgtf_memory/agent_console/experience_journal.jsonl

- 按 run_id 去重；
- 记录任务、状态、kind、route、最终结果摘要；
- 任务相似度检索（中英文词项重叠）；
- 治理提示注入：

  历史经验（仅作参考，不要照搬）

## 验证

experience 验收：

experience.record_done     PASS
experience.record_error    PASS
experience.dedupe          PASS
experience.recall          PASS
experience.prompt          PASS
experience.no_false_hit    PASS

门禁新增 experience，扩为 27 套。

版本号 2.11.175 → 2.11.176，缓存标记 2.11.176-experience。
