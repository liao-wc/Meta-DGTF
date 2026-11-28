# 持久化一致性自动巡检（2026-11-29）

脚本：`scripts/storage_patrol.py 120 20`

## 结果

```text
每 20 秒检查一次，共 2 分钟：
  goals=449
  memory=1333
  audit=5142
  ok=true

samples：6
ok_samples：6
总 ok：true
```

## 覆盖

```text
每次巡检：
  goals.json 合法/ID 唯一
  memory.jsonl 每行合法 JSON
  lesson_index 合法
  audit 哈希链完整
  App health ok
```

## 意义

```text
把一次性一致性复核变成可定时巡检，
长时间运行时可发现存储漂移。
```