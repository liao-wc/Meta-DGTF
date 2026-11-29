# 自反馈学习记忆更新（Round 19，2026-11-29）

## 总量

```text
memory：1839
done：1171
failed：668

planner arms：
  deterministic：709 / 625 done / 0 token / avg 7633ms
  mcp：371 / 357 done / 0 token / avg 1355ms
  cloud：19 / 14 done / 22319 token / avg 1175 tok / avg 22987ms
  local：6 / 6 done / 26615 token / avg 4436 tok / avg 33745ms
```

## 混合模式

```text
engine_first：373 / 357 done / avg 9788ms
deterministic_first：332 / 290 done / avg 6024ms
mcp_first：367 / 354 done / avg 1456ms
local_first：17 / 17 done / avg 13491ms
evidence_first：55 / 5 done / avg 4596ms（空转样本仍多）
```

## 解读
```text
云端臂已进入真实成本窗口（19 次，1175 tokens/次），
不是零样本配置；MCP 仍是最快 0-token 臂，
evidence_first 仍是待改善项。
```

## 产物

docs/reports/memory_learning_20261129.json