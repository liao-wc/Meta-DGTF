# 待发布变更

最后发布：App 2.10.60（2026-11-11）

## 待发布

暂无。下一小批量节点：2.10.70。

## 发布策略

- 小改动：累计 10 个版本后批量发布
- 中等改动：累计 5 个版本后批量发布
- 大改动：单独批量发布
- 日常只提交代码，不每版发布
- 不自动 git push
- App 状态条显示当前版本 v2.10.60
- Super Agent 接管 DSH 守护：统一守护 App/DSH 状态，MALFORMED_RESPONSE 自动记录并标记重试
- Super Agent 守护：DSH MALFORMED_RESPONSE 自动检测并重述（repairs=1 实机）
- DSH 本对话入口任务强制由 Super Agent 接管（配置或前缀触发）
- MALFORMED 自动重述增加基线，避免历史消息重放
- DSH 入口任务由 Super Agent 执行，结果显示在 App DSH 实时视图
- 从 Super Agent 面板/配置接管 DSH 的可见操作流程截图
- Super Agent 委派 DSH：结果提示保留 6 秒后再切 DSH 视图
- Super Agent 委派 DSH 提示保留并自动切 DSH 视图（实机确认）
- Super Agent 守护检测 DSH 轮次无回复异常并自动重试
- needs_turn_retry 单元测试 4/4：正常/异常/运行中/非运行
- 修复 self_check 的 _ms2 未定义 500，并显示守护健康
- DSH 委派结果自动写入 Super Agent 长期记忆（单元测试 6/6）
- self_check/状态条显示 DSH 委派学习计数与守护健康
- 修复 MALFORMED 误判助手自述导致重复重试；增加轮次重试上限（2 次/120s）
- Super Agent 恢复后自动继续未回复的 DSH 轮次（needs_resume）
- App 显示当前目标（已暂停/进行中）与目标全文；/api/agent/goal
- App 输入框新增“按目标自动执行”：Super Agent 自主运行 / DSH Agent 交给 DSH
- 输入框支持 /目标 + 任务/问题 触发按目标自动执行（移除按钮）
- App 状态条显示目标进行中/已暂停；/目标 后刷新目标面板
- 目标 active 自动创建执行 mission；修复 mission 存储并发写失败
- /目标 在 Super Agent 对话视图实时显示目标任务步骤与结果
- App 首屏自动显示运行中的目标执行 Super Agent 会话
- 目标执行中保持 Super Agent 对话实时视图，阻止空闲切 DSH；静态缓存串更新
- 目标连续多轮自动推进：round1 done → round2 running，携带上一轮结果摘要
- mission/queue worker 启动与子命令全部 CREATE_NO_WINDOW；实机无命令窗口
- 输入框上方目标栏：进行中/已暂停、暂停继续、编辑、删除
- 守护 App/DSH 探针增加 3 次重试；清理旧 MALFORMED 误判状态
- 目标栏从 composer 外移入输入框卡片顶部，单行省略+右侧操作
- 目标栏显示第 N 轮/执行状态，hover 显示目标全文
- 目标栏仅在目标执行/启动/暂停时显示，并紧贴输入框顶部
- 目标栏改到输入框外上方，紧贴 composer 卡片
- 目标栏与输入框同宽/同位移，位于输入框外上方并保留 8px 间距
- 首屏空闲/未执行目标时完全隐藏目标栏；仅 running/queued 或 /目标 启动时显示
- 首屏状态条不再常驻“目标进行中”，只保留目标执行栏
- 目标 mission failed/done 后立即隐藏目标栏，不再受启动窗口影响
- 支持 /目标停止、/停止目标；停止目标并停止排队/执行中目标任务
- 目标执行改为最小可验证推进；mission claim 使用 OS 级文件锁
- Super Agent 配置区新增目标暂停/继续、编辑、删除按钮（目标栏隐藏时仍可操作）
- 目标轮次失败自动生成一条降级/最小任务反思动作（去重）
- 目标轮次成功后自动生成“下一步”改进动作（goal_plan）
- 目标下一步动作自动注入下一轮并标记完成（goal_plan 闭环）
- 目标计划动作绑定 mission，按轮次完成/失败关闭
- goal_plan 只提取明确的“下一步：”段，避免误取正文
- 目标执行预算：默认 30 分钟间隔、100 轮/日上限；App 显示今日轮次
- 目标预算显示估算 token/成本（调用次数），默认 ¥2/M
- 目标预算可在 App 内编辑间隔/每日上限，默认 60 分钟/100 轮
- 新增 code_gate.py：补丁提案/备份/编译/单测/失败回滚
- 远程 API 必须显式开启 remote_api_enabled；mission/DSH 接管不再仅凭环境变量调用
- 目标轮次支持 deterministic 执行：本地无模型调用，输出守护/队列/动作可验证结果
- deterministic 目标完成后立即关闭 plan_action，避免计划悬挂
- deterministic 目标轮次执行 App 版本检查与守护/代码门单测
- deterministic 目标轮次 max_attempts=1，避免重复 claim 双执行
- Super Agent 对话任务由 DSH 接管：配置开关+转发到 DSH 当前会话
- 状态条显示“DSH接管”，self_check 返回 dsh_takeover_super
- deterministic 目标轮次检查 pending code_gate 补丁并纳入下一步
- code_gate 实跑：扩大 MALFORMED 识别范围，编译+单测通过后应用
- code_gate 应用补丁时保留原文件换行，避免整文件行尾变更
- self_check/状态条显示 pending code_gate 补丁数（按最新状态去重）
- 目标配置新增“立即执行下一轮”，立即打开目标执行对话
- 新增 /api/agent/code_gate 列表与 apply；第二个真实补丁应用成功
- Super Agent 配置显示 pending 代码补丁并可一键应用（编译+单测门禁）
- 打开 Super Agent 配置立即加载代码门 pending 数；UI 应用补丁已验证
- deterministic 目标自动应用 pending 代码门补丁（编译+单测门禁，失败回滚）
- 代码门显示 pending 与 applied 数量
- 过滤 SA EML 层路由推荐（0/1/both/all），按类别约束 active 推荐
- SA EML active 切换时重置一致性基线，避免历史无效推荐污染
- SA EML active 使用类别先验路由（无历史推荐时），active 路由一致 3/3
- mission_worker 增加 SA EML 类别先验兜底与错误记录
- DSH 配置（模型/推理/联网/权限/巡检间隔）嵌入 Super Agent 配置页并可保存
- Super Agent 配置显示架构控制面与 DSH/确定性/代码门/记忆状态
- mission worker 源码版本 sidecar：代码变更后自动替换旧 worker，避免旧逻辑常驻
- Super Agent 目标执行会话内嵌 DSH 执行器最近消息
- queue worker 也使用源码版本 sidecar，代码变更后自动替换
- App 2.10.71：DSH 内嵌架构、代码门 UI、worker 热替换、active 路由修复
- 首屏只保留 Super Agent 模式；DSH 会话/产物库改名为 Super Agent 会话库/产物库
- self_check 不再同步自探针 App，避免自身阻塞导致守护误报异常
- 目标保存/删除前自动写 super_agent_goal_backup.json，防误删丢失
- 目标增加 DSH 执行绑定（goal id/phase/revision），App 显示绑定状态
- file 类别 active 先验由 advanced 修为 state，匹配实际执行路由
- 目标绑定增加状态检测：ok/drift/stale/unbound，App 显示绑定状态
- Super Agent 会话视图常驻内嵌 DSH 执行器面板，5 秒刷新
- SA EML 自动升降级：一致性达标自动 active，active failures≥2 自动回退 shadow
- Super Agent 视图融合 DSH 会话过程：内嵌显示思考/工具调用/工具结果/助手输出
- 空闲自动切换到 Super Agent 融合 DSH 过程视图，不再切独立 DSH 视图
