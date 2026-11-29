# App SA 链路：DNT 与记忆检索（Round 103，2026-11-30）

## 记忆检索
```text
GET /api/autonomy/memory/search?q=混合分工&n=8
  ms 528
  ok=true
  rows=4
  返回 goal_title/lesson/engine/evidence 等持久记忆
```

## DNT 判定
```text
POST /api/dnt/plan
  task=本机窗口列表可用
  evidence=window_list/desktop_context 两条
  ms 17
  ok=true
  state=undecided，support=0.0，phase=soft
  prompt 正常返回（允许“不知道”，缺证据不硬编）
```

## 结论
```text
记忆检索和 DNT 都是毫秒级，App 链路可用；
DNT 的 undecided 是 fail-closed 设计，不是接口故障。
本轮无代码改动，普通模式未动。
```

## 当前
```text
App：2.16.168
目标：继续到余额不足或 09:00
```