# MCP 20 连击吞吐 + 目标丢失修复（2026-11-29）

## 吞吐结果

```text
count：20
done：20 / 20
planner_arm：mcp 20/20
avg_elapsed_ms：1730.3
max_elapsed_ms：2916
```

## 发现的真实缺陷

```text
GoalStore.finish / start / retry_or_fail 只有进程内锁，
不跨进程重载 goals.json
→ finish 可能用旧数据覆盖 add 刚写入的新目标
→ 20 连击时偶发 1 个目标凭空消失
```

## 修复

```text
finish / start / retry_or_fail 全部改为：
  with _xlock():
    self._data = self._load()
    再修改并保存
```

## 验证

```text
goal store stale finish keeps goals PASS
BACKEND RESILIENCE PASS 70 / 0
20 连击：20/20 done
```