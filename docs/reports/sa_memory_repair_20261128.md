# SA 记忆数据修复（2026-11-28）

## 问题

测试“记忆命中统计”时发现动作返回待审批，但旧 DNT 门判 ok，goal 被标记 done，并写入 memory。

## 修复

1. DNT 门已修：approval_required / “批准 act-” 不算完成。
2. 清理历史假完成记忆：
   - 备份：`dgtf_memory/autonomy/memory.jsonl.bak_20261128_191941`
   - 删除 goal_id：g-efbe5ca491bf、g-3d8d05019390
   - 保留修复后的失败记录 g-c670d6402240

## 修复后指标

```text
memory total：500（尾部窗口）
done：70
failed：430
memory_hit_runs：1
memory_hit_done：0
memory_hit_rate：0.0
```

## 结论

假完成记录不再污染 memory_hit_rate；后续待审批动作会进入 failed 路径而不是 done。
