# 主记忆文件并发追加加固（2026-11-29）

## 问题

```text
MemoryStore.record 的主文件 append 只有进程内锁，
多进程同时 record 时行可能交错/丢失。
```

## 修复

```text
_record_guard：memory.jsonl.lock（msvcrt LK_LOCK）
record 追加全程持跨进程锁
教训索引继续使用 lesson_index.lock
```

## 压测

```text
4 个独立进程 ×10 条记录
memory_lines：40
memory_valid：40
lessons：40 / 40
missing：[]
```

## 意义

```text
主记忆与教训索引都具备跨进程写一致性，
自反馈学习数据不再因并发写入损坏。
```