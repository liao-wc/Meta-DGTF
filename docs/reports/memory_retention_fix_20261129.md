# 记忆保留窗口修复（2026-11-29）

## 问题

```text
memory.tail() 最多只读 500 条
search/stats/lessons 都基于 tail
→ 老经验被新记录挤出检索范围
→ 韧性测试 runner retrieves memory lessons 失败
```

## 修复

```text
MemoryStore._MAX_TAIL = 5000
search：tail(2000)
stats：tail(5000)
lessons：tail(1000)
```

## 结果

```text
tail：1067 条
search('subprocess 解码')：2 条
stats.total：1067
BACKEND RESILIENCE PASS 67 / 0
```

## 意义

```text
长期记忆不再因为固定 500 条窗口丢失旧经验，
自反馈学习可回查到更早的教训。
```