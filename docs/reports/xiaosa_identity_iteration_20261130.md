# 小SA 与自我模型合并 / 自主迭代能力验证

## 二合一状态

- UI：小SA tab 内含“小SA · 自我状态”，无独立自我模型入口。
- 身份 API：identity.name=小SA，display_name=小SA。
- 底层仍按职责拆为 self_kernel（自我状态）与 autonomy/mission（执行循环），
  但对外是一个小SA身份，不再有两个独立入口。

## 自我迭代能力

- 能力列表包含：self_iteration、self_narrative。
- 预算：self_iterations 8/20 已用，剩余 12。
- 最近一次受控迭代：iter-20261130-140613-b29091，status=merged。
- 流程：propose → worktree → 测试/编译 → commit → 人工批准 → merge/rollback。
- 自主循环：autonomy daemon 运行中（idle），guard 心跳正常。

## 外部 DSH 会话

- /api/dsh/chats owner=SA，managed_by=sa。
- /api/sa/external/sessions：已采纳 50 条外部 DSH 会话为 SA 托管。

## 结论

能自主提出、隔离修改、测试并留下合并候选；
代码自改的最终 merge 仍保留人工批准闸门，不是无监督自改。
