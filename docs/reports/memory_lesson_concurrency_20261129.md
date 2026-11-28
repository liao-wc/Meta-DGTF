# 记忆教训索引并发修复（2026-11-29）

## 问题

```text
lesson_index 的 append 是读-改-写，
但没有跨进程锁；多个自治进程同时写会丢教训。
```

## 修复

```text
MemoryStore._lesson_guard：
  lesson_index.lock（msvcrt LK_LOCK）
_append_lesson 全程持锁读-改-写
```

## 压测

```text
4 个独立进程 ×10 条教训
lessons：40 / 40
missing：[]
stderr：[]
```

## 意义

```text
高价值教训索引在并发自治进程下不再丢写，
长期记忆与审计链一样具备跨进程一致性。
```