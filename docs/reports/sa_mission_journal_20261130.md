# SA 自主 mission 结果写入自我记忆（Round 123，2026-11-30）

## 改动
```text
autonomy_driver：
  mission 首次进入终态（done/blocked/failed/stopped）时，
  调用 self_kernel.append_journal() 写一条 autonomy_mission。
  只在状态迁移时写一次，不重复。
```

## 实测
```text
tmp_list mission：
  START ok=true
  12.3s 完成
  status=done，steps_done=1，stop_reason=budget_steps

journal 新增：
{"type":"autonomy_mission",
 "mission_id":"m-b31bd7ed16-21513",
 "goal":"列 tmp 目录并记录自主 mission 结果",
 "status":"done",
 "stop_reason":"budget_steps",
 "steps_done":1,
 "permission":"read-only",
 "seq":2532}
```

## 结论
```text
执行 → 结果 → 自我记忆 闭环成立；
只读 mission 也能留下可审计的自我反馈记录。
普通模式未动。
```

## 当前
```text
App：2.16.175
warnings：[]
```