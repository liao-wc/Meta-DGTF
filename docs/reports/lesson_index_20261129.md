# 高价值教训独立索引（2026-11-29）

## 问题

```text
主记忆文件是滑动窗口（tail 5000）
超过窗口的旧教训仍会丢失
```

## 修复

```text
record：lesson 非空且 outcome done/failed 时
  追加写入 dgtf_memory/autonomy/lesson_index.jsonl
索引上限 2000 条（保留最新）
lessons()：主记忆 + 索引合并去重
```

## 验证

```text
写入 LESSON_KEEP_XYZ 后清空主 memory.jsonl
lessons() 仍返回 LESSON_KEEP_XYZ
lesson_index.jsonl 存在且内容正确
BACKEND RESILIENCE PASS 68 / 0
```

## 意义

```text
高价值教训独立于主记忆窗口长期保留，
自反馈学习不会因数据量增长丢掉早期经验。
```