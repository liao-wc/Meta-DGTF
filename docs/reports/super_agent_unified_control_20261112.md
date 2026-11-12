# 统一 Super Agent 总控会话

日期：2026-11-12

## 目标

不管本地还是 DSH 会话，统一由一个 Super Agent 会话调度执行、显示过程并输出结果；同时能接管 App、完成更复杂的团队任务。

## 实现

### 统一会话

- 固定本地会话：`super-agent-main`
- 自动绑定独立完整权限 DSH 会话
- 所有单任务按顺序进入同一会话队列
- 统一状态接口：
  - `POST /api/super_agent/unified/run`
  - `GET  /api/super_agent/unified/status`
- 状态持久化：
  - `dgtf_memory/agent_console/super_agent_unified_control.json`

### 统一显示

Super Agent 配置页新增「统一总控会话」：

- 输入任务 + 模式（自动 / 本地-DSH 单任务 / 团队并行）
- 显示统一会话状态：本地会话、DSH 会话、耗时、消息数、排队位置
- 显示工具/结果步骤时间线
- 显示最终输出

### 接管 App

后端识别 App 控制意图并返回前端动作：

- 打开 Super Agent 配置 / 面板
- 打开历史、资料库、备份等页面
- 刷新 App 全部数据
- 「接管APP」默认进入 Super Agent 总控

### 复杂任务

复杂任务或「团队并行」模式自动进入闭环队列：

- 子1 / 子2 / 子3 并行执行
- 统一输出回显到统一总控会话

## 验收

脚本：

```text
scripts/super_agent_unified_check.py
```

结果：

```json
{
 "ok": true,
 "app_action": {"kind": "app_action", "status": "done", "target": "view-agent-config"},
 "local": {
   "start_kind": "local",
   "status": "done",
   "final": "统一总控验收通过",
   "local_session_id": "super-agent-main"
 },
 "team": {
   "start_kind": "team",
   "queue_id": "dshq-57ba777d291a",
   "status": "done",
   "final": "Super Agent 统一输出：统一团队验收通过（汇总来源：子1 / 子2 / 子3）"
 }
}
```

UI 实机：

```text
统一会话 · 执行中
本地会话：super-agent-main · DSH：session-a5b8bf78-d
已运行 2.7s · 消息 9 条
→ 完成，时间线显示 #42 工具 run_code / #45 结果成功
→ 最终输出：Meta-DGTF-道生三阶模型
```

App 接管实机：

```text
输入：打开历史
→ active page: view-chats
输入：打开 Super Agent 配置
→ active page: view-agent-config
```

## 已知限制

1. 统一会话过程显示目前为耗时/消息数/步骤级，不是逐 token 流。
2. App 接管动作目前覆盖视图打开与刷新，尚未覆盖全部 App 操作。
3. 团队任务结果通过闭环队列回显，子会话独立过程仍在原调度台展示。

## 自愈恢复

- 新增 POST /api/super_agent/unified/recover
- 状态接口返回 needs_recovery
- 前端轮询发现中断自动调用恢复
- 恢复动作：检查 DSH 健康；为本地会话创建新的完整权限执行会话；重新提交未完成任务；记录 recoveries；最多自动恢复 2 次；团队任务失败时重新入队。

### 自愈验收

recovery:
  needs_recovery_before: true
  recover_ok: true
  status: done
  final: 统一自愈验收通过
  dsh_session_id: session-c8d237f5-8de1-494e-bffb-99de4898a3c8
  recoveries: 1

界面自动自愈实测：
统一会话 · 完成
本地会话：local-recover-ui · DSH：session-9c5d561c-4
界面自愈成功

## 四闭环与组件健康

- 统一状态返回 components：App / DSH / 子会话数 / 本地模型 / DGTF 证据
- 统一状态返回 four_loop：治理、验收、学习、DSH 执行
- 新增 POST /api/super_agent/unified/heal：修复子会话登记、拉起并探测 DSH
- 前端显示组件健康与四闭环状态，并提供“自检修复”按钮

### 验收数据

components:
  app: true
  dsh: true
  children: 3
  local_model: true
  dgtf: true

team:
  four_party: true

heal:
  ok: true
  actions: children_state / dsh / dsh_health

整体验收：scripts/super_agent_unified_check.py → ok: true

## DSH 流错误恢复（tool input is invalid JSON）

- 新增 POST /api/dsh/stream/recover
- 向前端暴露 DSH 流错误；命中 invalid JSON / tool input 时显示“让 Super Agent 继续执行”
- 前端自动向 Super Agent 发起继续执行请求，并保留手动按钮
- 继续提示要求 DSH 从断点继续、重新生成合法工具参数 JSON、不重复已完成步骤

### 验收

stream_recovery:
  session_id: session-c76593da-6799-4f48-8e3f-8ed2ecd7f841
  ok: true
  accepted: true

统一验收脚本整体：ok: true

## App 重启后的未完成任务恢复

- 统一状态本地分支改用本地任务状态机判断：
  - 历史最后一条为 running 且后台任务注册不存在 → interrupted
  - 返回 needs_recovery
- 恢复接口自动换新执行会话并重新提交任务。

### 验收

脚本 scripts/super_agent_restart_recovery_check.py：

before:
  status: interrupted
  needs_recovery: true
recover:
  ok: true
  recovered: local
after:
  status: done
  final: 重启恢复验收通过
  dsh_session_id: session-eb969e98-7f36-4de0-8b13-d94a4f16f4e2
  recoveries: 1

结果：ok: true

## 上传入口任务恢复目标

原因：App 上传 DSH 本对话入口任务时只包装执行/修改/验证，没有携带当前目标和恢复要求，DSH 无法主动恢复目标。

修复：入口任务统一使用 _dsh_entry_wrapped，自动前置当前目标块，包含目标内容、状态/revision 和恢复要求；恢复提示同样携带目标上下文。

验证：入口包装输出包含【当前目标】、目标内容、active revision 8、以及“先调用目标工具恢复目标”。

## Super Agent 自愈脚本

新增 scripts/super_agent_self_heal.py，检查并修复统一任务恢复、DSH 目标非 active、DSH 流 invalid JSON、组件健康与队列 stale。

用法：
  python scripts/super_agent_self_heal.py
  python scripts/super_agent_self_heal.py --loop 30

实测：actions component_heal / queue_recover，components app/dsh/children/local_model/dgtf 正常，ok true。

## DSH 目标暂停/恢复与 App 同步

新增：

- POST /api/agent/goal/control（pause / resume）
- POST /api/dsh/commands/execute（任意 DSH 会话命令）
- Super Agent 对话识别“暂停目标 / 恢复目标”并执行控制

验收脚本 scripts/dsh_goal_control_check.py：

- 创建测试 DSH 会话
- /goal 目标控制验收 -> active
- /goal pause -> paused
- /goal resume -> active
- 恢复主会话后 App 与 DSH 目标绑定 status=ok
- sync_ok=true

主目标：active revision 10，App dsh_goal 绑定同一 goal id。

注意：对当前主目标执行暂停会中断当前轮次；恢复需通过 /goal resume 或 App 恢复接口。

## App 服务守护与端口隔离

- 新增 scripts/app_service_supervisor.py：外部检查 8765 健康；仅在服务不可达且端口空闲时拉起，不绑定额外端口。
- 验收套件默认只跑 API 套件，不启动浏览器；UI 套件改为 --with-ui 显式开启。
- 验收前先检查 App health，App 不可用时直接退出，不启动/不占用 8765。
- 验证：无浏览器套件全部 PASS，验收后 App health 200。

### 无浏览器验收结果

local_sa_e2e / unified_control / restart_recovery / goal_control_sync / self_heal 全部 PASS；总耗时 85.6s。

## App 守护单实例

- 外部守护 app_service_supervisor.py 使用文件锁 app_supervisor.lock 保证单实例。
- App 统一状态里的 app_supervisor 通过锁探测真实运行状态，而不是只看 PID 文件。
- 修复两个守护进程重复运行的问题。
- 验证：App 健康 200，守护进程唯一，components.app_supervisor=true。

## 目标 active 但 disarmed 的自动恢复

根因：DSH goal 的 phase 可以是 active 而 activation=disarmed；此前控制接口看到 phase==active 就短路，没有执行 /goal resume，因此守护消息无法重新激活目标。

修复：

- 控制接口不再按 phase 短路，始终执行 /goal resume；
- 每次 DSH 消息发送、流恢复、守护 tick 后自动确保 /goal resume；
- 守护检测到其他会话目标占用主视图时，恢复主会话与主目标；
- 移除“工具 JSON 失败就用自然语言最终答案/重新开启目标”的回退提示。

验证脚本 scripts/dsh_goal_rearm_check.py：

- 创建目标：active / armed
- 发送普通消息后：active / disarmed
- 执行 /goal resume 后：active / armed
- 结果：ok=true

## 首屏统一入口与 DSH Agent 按钮

- 首屏输入框新增“统一 Super Agent”与“DSH Agent”两个模式按钮。
- 选择统一 Super Agent 后直接发送：调用 /api/super_agent/unified/run，在对话页显示调度状态、步骤和最终结果。
- DSH Agent 按钮单独切换到 DSH 对话模式。
- 首屏默认不再自动打开 Super Agent 配置页；统一入口从首屏输入框进入。

## 批量任务压力验收

问题：独立执行会话残留自己的 goal，简单回复任务会被模型跑成目标检查，导致任务长时间不结束。

修复：

- 本地执行 worker 在发送任务前对独立 DSH 会话执行 /goal clear；
- 重置 super-agent-main 绑定到新的完整权限会话；
- 守护加入卡死任务检测与取消。

结果：

- 单任务干净输出：10.5s
- 批量 5 个任务全部完成：10.3 / 6.3 / 6.2 / 6.4 / 6.1s
- 历史 5 个任务全部 done，不丢单
- 完整 API 验收 7/7 PASS，总耗时 142.4s

## 统一入口接入 V2 主执行链

- 统一运行新增 mode=v2，后台调用 agent_console.v2main_run。
- V2 结果包含 run_id/lanes/answer/elapsed，统一状态与 UI 可直接显示。
- V2 失败时自愈重跑一次。
- 验收脚本 scripts/super_agent_v2_check.py：
  - task: 请计算 1+1
  - kind: v2
  - status: done
  - lanes: deterministic
  - final: 2

完整 API 验收：8/8 PASS，总耗时 123.5s。

## 工作区任务自动进入 V2 主链

- mode=auto 时识别工作区/文件/统计类任务，自动切换 mode=v2。
- 返回 route_reason=workspace_task -> v2。
- 实测任务：列出当前项目目录的文件并统计数量
  - kind=v2, mode=v2, status=done, elapsed=0.4s
  - final 返回工作区文件列表
- 完整 API 验收：9/9 PASS，总耗时 153.8s。

## 模型分类路由与取消释放槽位

- 统一运行 auto 模式接入本地模型三分类：v2 / team / local；
  - 工作区关键词 → v2
  - 明确“只回复”短任务 → local
  - 复杂任务由本地模型选择 v2/team
- 新增 /api/super_agent/route 与 scripts/super_agent_route_check.py。
- 本地任务取消后 worker 2 秒内检测并释放并发槽位，避免等待槽位任务卡死。
- 验收支持 --only 分批运行，避免长套件超时与残留。

实测路由：

- 你好 → local
- 读取文件列表并统计数量 → v2（workspace_task）
- 检查项目代码并修复 bug → v2（local_model）
- 从多个角度全面调研架构 → v2/team

分批验收：

- group1（local_sa_e2e / batch_stress / v2_chain / v2_auto_route / unified_route）：5/5 PASS，62.9s
- group2 部分通过：restart_recovery / goal_control_sync / goal_rearm / self_heal PASS
- unified_control 在长套件期间受后台残留验收矩阵进程与 App 守护重启干扰，已定位并清理外部 acceptance_matrix 进程；后续需单独复验。
