# SA 记忆检索 API + 工具（2026-11-28）

## 新增 API

`GET /api/autonomy/memory/search?q=...&n=...`

返回持久记忆：

- goal_title / lesson
- dnt（state/support/phase）
- engine（backend/layer_chain/evidence_types）
- evidence

实测：

```text
q=subprocess → n=1
命中 subprocess 解码防护经验
```

## 新增 SA 工具

`sa_memory_search`

- 输入：query / n
- 内部调用上述 API
- 输出：命中经验列表
- SA 工具总数：11

实测：

```text
execute("sa_memory_search", query="subprocess", n=2)
→ ok=true, n=1
```

## 意义

SA 的自主学习从“被动注入历史经验”升级为：

```text
主动检索记忆 → 复用失败→修复模式
```
