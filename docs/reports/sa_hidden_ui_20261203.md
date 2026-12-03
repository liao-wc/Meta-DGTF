# SA 隐藏界面收口（2026-12-03）

## 背景

用户问“SA 还有哪些隐藏界面”。排查发现两类隐藏：

1. 三个配置页区块被 CSS 与 JS 双重隐藏（非白名单区块被搬进 display:none 容器）；
2. 若干独立页面只能直接输 URL（/chatbot、/long_task.html、/static/_accept.html、/static/index.v1.html）。

## 实测结论（隐藏区块可用）

- 临时恢复三块后真实浏览器渲染成功，并显示真实运行数据：
  - 调度台：队列、plan 进度、子会话、角色灯、统一输出；
  - 统一总控：自动调度/自检修复、汇聚过程、来源过滤；
  - 本地任务：并发上限、运行中任务。
- 后端接口实测 200：/api/super_agent/unified/status、/timeline、/api/agent/local/jobs。
- 关键坑：仅去掉 display:none 不够，initSuperAgentUnified() 只在页面加载时可见才启动轮询，
  恢复后需显式调用 pollSuperAgentUnified()。

## 隐藏区块清单（隐藏容器实测枚举 16 项）

    sa-memory-observe-sec / sa-console-sec / sa-unified-control-sec / sa-local-jobs-sec
    sa-architecture-sec / sa-autonomy-sec / sa-overview-sec / sa-sessions-sec / sa-goal-sec
    sa-executor-sec / sa-learning-sec / sa-dsh-actions-sec / sa-dgtf-sec / sa-tasks-sec
    sa-backend-status / dsh-health-banner

## 最终改动

- 运行观测并入 SA 可视化：新增分区「运行观测」，承载 4 个区块
  调度台 / 统一总控 / 本地任务 / 长任务；
  原来独立的「SA 运行」页与工具栏按钮已移除；
  app.js 的 startSaRunPolling() 在切到该分区时启动，每 3s 仅在该分区可见时轮询；
  默认「总览」分区下运行区块保持隐藏。
- 系统观测分区：3 个动态观测项（记忆 EML 观测 / 后端状态 / DSH 健康）
  从隐藏容器改挂到 SA 可视化「系统观测」；隐藏容器 #sa-ops-hidden 不再创建。
- 清理冗余：删除 9 个旧静态区块与 .sa-config-view-hidden 类；
  删除旧版工作台（index.v1.html / app.v1.js / style.v1.css）与验收台（_accept.html）；
  保留 Chatbot 与长任务两个独立页面，收进「工具与页面」分区（2 张卡片，新窗口打开）。
- 配置页保持 6 个可见配置区块。

## 验证结果

- 浏览器实测（真实浏览器 + 脚本驱动分区切换）：
  - 总览分区默认不显示运行区块（feedVis=false）；
  - 运行观测分区：feedH=650、gVis=true、errs=0；
  - 系统观测分区：slotKids=3；
  - 工具与页面分区：cards=2、iframes=0；
  - 配置页：boxH=1227、secs=6、ops=false、slotKids=3、errs=0。
- 单测：42 passed（engine mount / chat actions / backend impls）。
- 对话回归：基础 12/12 + 扩展 28/28 = 40/40（2.16.594 发布轮）。
- 发布：APP 2.16.595；health=[]、pending=0。

## 回滚方式

- 仅改 dgtf_app/static/{index.html,app.js}；git revert 对应提交即可。
- 删除的旧版页面/验收台如需恢复，可从 git 历史取回；后端接口与数据未改动。


## 追加：小SA 完整界面（2026-12-03 晚）

在「小SA」tab 内补齐此前“后端有、界面无入口”的功能：

- 模板：新增「删除模板」（delete_template）与「预览模板」（preview_template）；
- 任务：新增「改目标」（edit_goal，启动后修改目标 / Round 上限）；
- 执行记录：新增/执行器任务列表（/api/agent/missions），每行支持详情、重跑、
  取消（/api/agent/missions/<id> 与 /cancel、/retry），结果在面板内展开；
- 本地自治任务：目标输入 + 「本地自治执行」（/api/agent/local/mission）；
- 自我能力总览：并行只读拉取 /api/self/* 共 15 项（status/skills/tooling/uia/
  vision/win32/official/workbuddy_skills/software/outcomes/permissions/repair/
  self_cycle/sa_mcp/watchdog），显示可用数；
- 自治循环：复活原先只有 JS 没有 DOM 的自治面板（状态/目标/启动/停止/单次/
  处理待答/处理审批/外部投递），按展开状态轮询，避免常驻开销。
- 小SA tab 仍位于 Super Agent 面板内；新的折叠区默认收起（执行记录默认展开）。

## 小SA 完整界面验证

- 真实浏览器：
  - 小SA tab 可见，mission 高度 2072（含新增折叠区）；
  - 执行记录渲染 686 字符（真实任务列表）；
  - 自我能力：可用 15/15；
  - 自治循环：显示真实状态「运行中 · 待办 3 · 完成 1136 · 失败 207 · 待批 1」；
  - 模板预览按钮可用（无选择时提示“先选择一个模板”）；
  - window.__errs = 0。

- 发布状态：2.16.596 被余额守卫拦截（余额低于 1 元阈值），充值后执行
  python scripts/app_self_release_guard.py --once 补发布。

## 补充：自我状态 / 消息的位置

- 自我状态与「SA 发给我的消息」原在小SA面板最底部（新折叠区之后），不易发现。
- 已调整：自我状态区块移动到「执行记录」折叠区之前；
  小SA 标题旁新增「自我状态」「发给我的消息」两个直达按钮。
- 浏览器实测：self 位于 mission 子节点索引 13、执行记录 14；
  两个直达按钮点击后对应区块 top=0；window.__errs=0。

## 重新设计：小SA 界面布局（2026-12-03 深夜）

布局从“平铺一行行”改为分组卡片 + 折叠区：

1) 任务主控：目标（整行）/ 步数 / Round 上限 / 权限 / 确认写 / 演练 /
   只出计划 / 危险工具确认 / 长期 / 间隔 / 每日上限 / 开始·暂停·恢复·停止·改目标
2) 快动作：状态/窗口/进程/磁盘/CPU/文件/网页/最新报告/截屏/本地快答
3) 动作与模板：模板选择 + 载入/存为模板/删除模板/预览模板 + 动作 JSON + 预览
4) 当前任务与计划：待批计划行 / 任务列表 / 运行日志
5) 执行记录 / 本地任务（折叠，默认展开）：刷新执行记录 / 本地后端健康（含按设计
   不启用说明）/ 刷新健康 / 对账恢复 / 本地自检 / 本地自治任务 / 执行记录列表与详情
6) 自我状态（由 layout 插入到「自我能力」之前）：状态/自我模型/迭代/消息
7) 更多：自我能力总览（16 项，含 /api/sa/self/continuity 连续性）/
   自治循环（状态/目标/启动/停止/单次/待答/审批/外部投递）

标题栏保留「自我状态」「发给我的消息」「刷新」三个直达/操作按钮。

### 本轮补漏

- 新增入口：本地后端健康（/api/agent/local/health，按设计不启用时显示原因）、
  对账恢复（/api/agent/local/reconcile）、本地自检（/api/agent/local/selftest）；
- 自我能力补充「连续性」（/api/sa/self/continuity），能力总览变为 16 项；
- 未纳入小SA（属于其他位置）：本地聊天 bind/switch/chat、会话权限
  session_permissions、发布管理 self_release_*、本地 cleanup/config/jobs
  （配置页或 SA可视化运行观测）。

### 重新设计验证

- 浏览器实测：小SA 卡片 4 个、折叠区 3 个；本地健康显示「按设计不启用」；
  自我能力「可用 16/16」；滚动/直达按钮正常；window.__errs = 0。

## SA 日报：自动汇报修复 + 界面入口（2026-12-04 凌晨）

排查结论：日报功能一直存在，但“自动向我汇报”没有真正落地——
messages.jsonl 里从未出现过一条 SA日报消息。

原因：partner_loop 只在“当天日报文件不存在且已过 daily_brief_at”时生成日报，
生成后由 autopilot 发一句摘要；但若日报文件已存在（例如手动生成/其它调用），
永远不会补发汇报；且消息 kind 被映射成 guard，无法从消息列表识别。

修复：
- partner_loop 新增每日一次投递：当天日报文件存在且未汇报过 → 推送
  “SA 日报 <date> 已生成 + 摘要前几行 + 完整文件路径” 到 SA 消息，
  kind=SA日报，并用 partner_loop.json 的 daily_brief_delivered 去重；
- autopilot 的旧摘要逻辑只在投递失败时兜底，避免一天两条；
- 新增 /api/sa/autonomy/daily_brief/push（写 outbox + 可选 webhook）；
- 修复旧 daily_brief.build 写死 20261124 文件名的问题；
- 小SA 新增「SA 日报」卡片：生成/加载今日日报、推送日报、标题栏「日报」直达；
  日报正文直接显示在卡片内。

验证：
- 消息：/api/self/messages 出现 kind=SA日报 的消息（含摘要与文件路径）；
- 接口：/api/sa/autonomy/daily_brief → ok，answer 741 字；
        /api/sa/autonomy/daily_brief/push → ok，file=True, webhook=False；
- 浏览器：小SA「SA 日报」卡片加载 741 字，状态显示
  “已生成：docs/reports/sa_daily_20261203.md”；消息区 chatHasDaily=true；errs=0。

配置：日报生成时间在 dgtf_memory/autonomy_policy.json 的 daily_brief_at（默认 00:00）；
完整日报落盘 docs/reports/sa_daily_YYYYMMDD.md；聊天里说「SA 日报 / 今日简报」可随时看全文。

## 小SA「学习 / 反馈 / 迭代」明细卡（2026-12-04 凌晨）

新增引擎只读聚合模块 dgtf_engine/sa/learning_detail.py
与接口 /api/sa/self/learning_detail，把分散的学习/反馈/迭代数据汇总：

- 自主学习：enabled / runs / day_runs / interval / stage / last_plan
- 最近学习笔记：learning_notes.jsonl 尾部 5 条（标题/动作/结果/摘要）
- 学习事实：learning_facts.json 事实数
- 技能：skills.jsonl 总数 / active / candidate / 最近技能
- 反馈学习：feedback_state.json 轮次 / 最近自测 checks / 最近测验 / 最近修复
- 最近迭代：dgtf_memory/self/iterations/*.json（状态/假设/changes/checks）
- 失败教训：docs/reports/failure_lessons_latest.json 派生条数 + 最近 5 条
- 学习闭环报告：docs/reports/learning_loop_report_latest.md 全文（可展开）

小SA 新增卡片：标题栏「学习」直达；卡片含刷新明细、学习闭环报告展开/收起、
最近学习、反馈学习、最近迭代、失败教训/修复。

浏览器实测（2.16.598，UI 缓存标记 2.16.599-ui）：
summary=183 字、notes=430 字、feedback=288 字、iterations=319 字、
failure=358 字、report=1866 字，window.__errs=0。

发布状态：余额 ¥0.85 < 守卫阈值 ¥1，2.16.599 暂未发布（充值后补发）。

## SA 自主行为总开关（2026-12-04 凌晨）

把分散的自主控制收敛为小SA 标题栏唯一开关「SA 自主：开 / 关」：

- 开关控制四件事：自治循环 / 守护自检（autopilot+daemon）/ 自主学习
  （learning_agenda）/ 自我迭代与自我状态（self_kernel pause/resume）；
- 后端 GET/POST /api/sa/autonomy/master：
  GET 返回 enabled + parts（autopilot/autonomy/self/learning）；
  POST {enabled} 依次设置 learning、autonomy、self、autopilot 并回读状态；
- 重复入口收编：自我状态的暂停/恢复/停止、自治循环的启动/停止、
  Super Agent 工具栏「SA守护自检」按钮都隐藏，只保留高级细节操作
  （单次/处理待答/处理审批/外部投递）。

验证（真实浏览器点击）：
- 点击关：按钮「SA 自主：关」，enabled=false，actions =
  learning:off / autonomy:off / self:pause / autopilot:off；
- 点击开：按钮「SA 自主：开」，enabled=true，四类全部恢复；
- 6 个重复入口 offsetParent=false（已隐藏）；window.__errs=0。

发布状态：余额 ¥0.55 < 守卫阈值 ¥1，2.16.600 暂未发布（充值后补发）。

## SA 可配置选项同步到配置页（2026-12-04 凌晨）

配置页新增「SA 自主运行配置」区块（sa-runtime-sec），把此前散落在
小SA 卡片、自治面板、接口与 JSON 里的运行配置集中到 SA 配置页：

- SA 自主总开关（等价于小SA 标题栏开关）
- 自主学习：启用 / 间隔秒
- 守护自检：启用 / 自检间隔 / 知识检索间隔 / 学习轮间隔 /
  热门话题间隔 / 自我周期
- 日报：生成时间 HH:MM
- 自动执行低风险提案
- 自治循环默认：步数 / 间隔 / 需复核 / 允许自我修改

后端新增聚合接口：
  GET  /api/sa/config → master / learning / feedback / autopilot / policy
  POST /api/sa/config → 局部更新（learning → learning_agenda；
  autopilot → agent_autopilot.json 并按需启停；policy →
  autonomy_policy.json；master → 总开关）
master 开启自治循环时按 policy 里的 loop_steps/interval/review/
self_modify 启动。

验证（真实浏览器）：
- 配置页区块可见，父容器 dgtf-agent-config-box（未被隐藏布局挪走）；
- 加载值：master=true、学习间隔 180、自检间隔 120、日报 00:00、
  自动执行低风险=true；
- 点击保存 → 「已保存：learning / autopilot / policy」，errs=0。

发布状态：余额低于 ¥1 守卫阈值，2.16.601 暂未发布（充值后补发）。

## 首页头「状态同步」提示移除（2026-12-04）

用户要求去掉标题旁「状态同步：HH:MM:SS」。
- 删除 index.html 的 #env-sync-hint 元素；
- 删除 refreshEnvInfoFast 里对它的写入；
- 相关 tooltip 文案从「状态同步于」改为「更新于」（保留更新时间，仅去掉“状态同步”字样）。
验证：首页 body 内不再出现“状态同步”；window.__errs=0。
发布状态：余额低于 ¥1，2.16.602 暂未发布（充值后补发）。
