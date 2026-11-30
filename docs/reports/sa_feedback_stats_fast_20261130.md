# SA feedback stats 性能修复（Round 111，2026-11-30）

## 热点
```text
FeedbackMemory.stats() 5.6s
其中 _eml() 6.2s：每次实例化 48MB MemoryLake，只为判断 enabled。
```

## 修复
```text
新增 _eml_enabled_fast()：只检查 EML 模块可导入，不实例化 MemoryLake。
stats() 改用该函数。
```

## 实测
```text
stats()：5620ms → 78ms
/api/sa/feedback?limit=10：
  首次 987ms（原 6858ms）
  二次 19ms
/api/autonomy/status：
  首次 923ms，二次 10ms

App：2.16.174
warnings：[]
```

## 边界
```text
只改 SA FeedbackMemory 统计路径，不改变 EML 写入/检索逻辑。
普通模式未动。
```