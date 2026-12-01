# 真实业务第4轮：小SA Mission 输出闭环

## 场景

- 小SA 只读 Mission：读取 dgtf_memory/dsh_guard.json 并报告 enabled。

## 发现的问题

- Mission 执行成功（status=done，steps_done=1，last_note=actions:ok），
  但状态里没有动作实际输出，用户看不到 enabled 值。

## 修复

- autonomy_driver._summ 增加 last_output 与 last_note 字段。
- 只读动作输出进入 Mission 状态/API。
- App 2.16.258。

## 真实验收

- 重跑同一 Mission：
  mission_id=m-1d1ce9f1d5-17298。
  status=done，plan_backend=actions，plan_ms=5289。
- 状态 output 实际返回 dsh_guard.json 内容：
  enabled=true。
- health warnings=[]。

## 结论

- 小SA Mission 从“只能看到 actions:ok”升级为可看到实际动作结果。