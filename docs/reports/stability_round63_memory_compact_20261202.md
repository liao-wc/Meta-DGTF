# 第63轮：服务恢复 + EML 热记忆压缩，P0/P1/P2 21/0

## 辅助服务

- BGE 8771：200；本地 LLM 8772：ready；
- 8773 shim 已退役（低风险，App 自动降级）。

## 真实失败与修复

- verify_p0p1p2: eml_hot_compacted 失败（memory.jsonl 191MB > 6MB）。
- 常规 GC 因 semantic refs 保护仍留13MB。
- 新增 scripts/compact_hot_memory.py：
  - 保留最新 semantic（1324 条）；
  - 保留最近 5000 条 episodic；
  - 其余 18565 条追加 memory.archive.jsonl（不删除）；
  - 备份 + manifest。
- 结果：memory.jsonl 13,015,455 → 3,552,400 字节。
- verify_p0p1p2：PASS 21 / FAIL 0。

## 状态

- App 2.16.370，health warnings=[]。
- fast_gate：42/42 PASS（上一轮）。
- guard project_ok=True，残余低风险。