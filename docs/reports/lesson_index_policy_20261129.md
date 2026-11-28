# 教训索引接入策略/搜索（2026-11-29）

## 链路

```text
policy 已使用 memory.lessons(8)
→ 自动包含 lesson_index 高价值教训

search 主记忆无命中时回查 lesson_index
→ 老教训仍可被检索到
```

## 验证

```text
写入 LESSON_SEARCH_XYZ 后清空主 memory.jsonl
search('LESSON_SEARCH_XYZ') → 命中
BACKEND RESILIENCE PASS 69 / 0
```

## 意义

```text
旧教训不仅保留，还能重新进入规划/检索上下文，
完成“学习—保留—复用”的闭环。
```