# 统一 Super Agent · 隔离式实机验收报告

日期：2026-11-12 22:54（Asia/Shanghai）

## 目的

在不占用生产统一会话（super-agent-main）的前提下，对统一总控做可重复的实机验收：
组件健康、四闭环快照、目标绑定、App 接管意图、隔离本地会话真实执行（含工具调用）、自愈接口。

## 新增

- `scripts/super_agent_acceptance_matrix.py`：隔离式验收矩阵（JSON + Markdown 报告，逐用例落盘，失败退出码 1）。
- 安全护栏：
  - 明确拒绝对 super-agent-main 派发任务；
  - 隔离会话先走 `/api/agent/local/bind`，仅当 `auto_executor=dedicated` 才执行，回落主会话则跳过；
  - 可选用例（recovery / team）会短暂改写 `super_agent_unified_control.json`，在 finally 中恢复原样。

## 实跑结果

命令：

```text
python scripts/super_agent_acceptance_matrix.py --with-complex
```

结果：9/9 PASS（无残留失败）；报告：`runs/super_agent_acceptance/20261112_225455/report.json`

| 用例 | 结果 | 耗时(s) | 关键读数 |
|---|---|---|---|
| health | PASS | 0.01 | App 2.11.31 |
| dsh_health | PASS | 0.01 | state=ok，rpc=573ms，circuit 关 |
| components | PASS | 0.02 | app/dsh/local_model/dgtf 均 true，children=3，app_supervisor=true |
| four_loop | PASS | 0.01 | run_id=closed-20261112_224531-7c1dca49，four_party=true |
| goal_binding | PASS | 0.02 | id=goal-14a90152…，phase=active，revision=14 |
| app_action_map | PASS | 0.10 | 7 个接管意图全部命中（历史/配置/资料库/刷新/暂停/恢复/接管APP） |
| local_simple | PASS | 8.17 | 隔离会话执行，final=隔离验收通过 |
| local_complex | PASS | 14.63 | 需要工具调用的任务，tool_calls=1，final=复杂任务验收通过 |
| heal | PASS | 0.90 | actions=children_state/dsh/dsh_health，组件全绿 |

隔离会话（真实创建，互不覆盖）：

- local：`sa-accept-1794495295-simple` → dsh：`session-01047d61-8f0c-424c-810e-437dbac128fa`
- local：`sa-accept-1794495295-complex` → dsh：`session-06a42fdb-b817-4fbe-86c4-9cd9eba68838`

## 结论

- 统一总控的组件观测、四闭环快照、目标绑定、App 接管意图、隔离本地执行（含工具调用）与组件自愈接口均可用。
- 隔离会话可以承担“非简单问答”的任务：complex 用例实测 1 次工具调用、14.6s 完成。

## 发现的问题（未修）

1. **目标上下文被注入到不持有目标的执行会话。**
   `_dsh_goal_context_block()` 取的是 App 当前会话（主会话）的目标，而 `_super_agent_unified_run`
   的本地分支把它通过 `_dsh_goal_resume_prompt()` 注入 `super-agent-main` 绑定的独立 DSH 会话。
   该会话并不持有目标，却收到“必须立即 update_goal resume”的指令。
   本会话实测：`get_goal` 返回 `paused (revision 2)`、`activation=disarmed`，与提示块声称的
   `active (revision 14)` 不是同一个目标实例。
2. **模型无法恢复被暂停的目标。**
   对上述 goal 调用 `update_goal(action=resume)` 被平台拒绝：
   `the model cannot resume a paused goal; the user must resume it`。
   需用户在 App / DSH 中执行 `/goal resume`。

## 未覆盖（默认不跑）

- `--with-recovery`：未完成任务恢复。原因：恢复路径会把主目标块注入隔离会话，
  存在让新会话误建目标并自行展开的风险；应先修问题 1 再验收。
- `--with-team`：团队并行。原因：会改写 `dgtf_memory/closed_loop/latest.json`（生产四闭环快照），
  且当前快照已是有效验收数据，建议在专用时段运行。

## 下一步

1. 用户恢复本会话目标（或确认以 App 主目标 revision 14 为准，取消本会话重复目标）。
2. 修 `_dsh_goal_context_block` / `_dsh_goal_resume_prompt`：按目标会话归属决定注入“恢复指令”还是“只读上下文”。
3. 修复后补跑 recovery / team 用例并纳入验收报告。
