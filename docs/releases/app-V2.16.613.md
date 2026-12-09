# Meta-DGTF App V2.16.613

## 内容

把前三阶段的三个纯函数模块真正接进 SA 执行路径。此前它们判据齐全但无人调用
（「定义了没人调」），本轮完成接线，且默认行为不变。

## 接线一：门禁推断进自主验证环

- `Verifier.run_tests("auto")` 新增分支：按变更文件推断门禁并依次执行，
  首个失败即返回并带上 `failed_gate`。
- `Verifier._changed_files()` 改为 `git diff --name-only` 三路合并
  （工作区 / 暂存区 / 未跟踪）。
- `autonomy/loop.py` 新增开关 `DGTF_SA_AUTO_GATE`：未显式指定 tests 且开关开启时
  自动推断门禁。**默认关闭，保持「未指定就跳过测试」的原有行为。**

★ 修复一个真 bug：原先用 `git status --porcelain` 解析，而 `_git()` 对整段输出做了
`strip()`，第一行 ` M dgtf_engine/...` 的前导空格被吃掉，`ln[3:]` 把路径首字符也切掉，
`dgtf_engine/...` 变成 `gtf_engine/...`，导致门禁推断错位。判据里有专项回归断言。

## 接线二：轮次压缩进消息拼装

- `context_budget.compress_early_turns()`：压缩早期 user/assistant 的正文，
  **只改 content，不动 role / tool_calls / tool_call_id**，因此消息序列始终合法。
- `prune_messages()` 新增 `compress_turns` / `keep_recent_turns` 参数，默认关闭。
- `autonomous.py` 两处调用接入开关 `DGTF_SA_COMPRESS_TURNS`，默认关闭。

★ 修复一个隐含缺陷：主循环原以 `pruned or deduped` 判断是否替换 messages，
只压轮次而未剪工具时结果会被丢弃。条件已补 `turns_compressed`，并把该字段写入
`context_pruned` 审计事件。

## 接线三：复杂度评估进编排计划

- `DynamicOrchestrator.plan()` 改为包装：原逻辑移入 `_plan_core()`，
  外层附加 `complexity` / `planned_steps` / `parallel_points` / `complexity_reason`。
- **只加只读字段，不改 mode / layers / tools / backends**，异常时退回原计划。
- `complexity_signals()` 从任务文本词法提取疑似文件路径与是否需要执行验证。

## 判据

- `scripts/tests_sa_wiring.py`：22 项断言，含路径首字符回归、auto 路由、开关默认关闭、
  结构安全（tool 配对）、mode 不被复杂度改写。
- `fast_gate` 新增第 48 项 `sa_wiring`；A5f 47→48；README/快照数字 48/48。

## 门禁

- `fast_gate` **48 / 48**
