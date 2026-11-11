# 待发布变更

最后发布：App 2.10.50（2026-11-11）

## 待发布

暂无。下一小批量节点：2.10.60。

## 发布策略

- 小改动：累计 10 个版本后批量发布
- 中等改动：累计 5 个版本后批量发布
- 大改动：单独批量发布
- 日常只提交代码，不每版发布
- 不自动 git push

- 陈旧 Worker pid 清理
- SA EML 一致性路由归一化
- App 实机验收脚本与截图
- 技能库面板 ID/函数冲突修复
- SA EML 显示修复
- 可见 Edge 实机验收（8765）
- 任务列表自动轮询刷新
- SA EML active/shadow 一致性口径分离
- 可见实机验收更新（active/shadow 指标）
- 可见灰度开关实机验收
- Critique 一键生成改进任务 UI
- 提案解析 UI
- 固定实机浏览器控制服务（9223）
- App 实机操作客户端/操作器
- 提案解析按钮实机验收
- 技能库历史噪声清洗
- 技能库持久化迁移
- 固定实机浏览器自恢复 helper
- 技能库数值变体合并（17→7）
- 固定浏览器真实 active 样本验收
- SA EML 灰度分类/路由白名单（API/UI）
- 白名单真实 active 样本验收
- 固定浏览器 active 样本累积 6/6
- 完整 App 实机验收脚本（固定浏览器）
- 失败自动生成下一轮改进任务（有 open 提案/冷却时跳过）
- 提案解析+改进任务生成实机闭环
- App 任务实时步骤展示（自动轮询）
- 实时步骤运行/完成截图验收
- 固定浏览器 active 7/7 实机验收
- 提案全部 resolved
- App 首屏输入框实机测试
- 固定浏览器 type 输入接口
- 自动改进任务真实排队/提案生成实机验收
- 自动改进 mission 完成并生成 open 提案
- 固定浏览器全屏模式（F11）
- 固定浏览器全屏常驻（ensure 自动 fullscreen）
- 总结/读取意图接入自主循环
- 固定浏览器启动即全屏
- 固定浏览器单实例守护（清理重复服务）
- 固定浏览器最大化窗口（非全屏）
- 首屏 README 第一行/总结确定性摘要
- 固定浏览器跨 App 重启保持（单实例/端口清理/重试）
- 首屏输入回归测试（算术+README摘要）
- 技能库容量 50 与保留评分淘汰策略
- 技能面板显示 14/50
- 固定浏览器人类式实时操作首屏验收
- 自动改进周期调度
- Supervisor 自动改进周期实机（mission-159c4687d2 done，提案 open）
- 自动改进提案在 App 中解析（6 条全部 resolved）
- 固定浏览器不自动置顶（取消 focus，保持 NOTOPMOST）
- 提案按失败签名去重（7 天窗口）
- 提案解析写入 outcomes
- 实机测试结束统一回到 App 首屏
- 自动改进同失败 30 分钟内去重
- 提案按失败签名去重 + outcomes 回写- 历史提案签名回填与合并（6→1）
- 首屏运行写入 SA EML/self_learning（真实样本+1）
- 浏览器客户端 500 重试与去 GET 回退
- App 分步实机验收截图（首屏/模式/配置/学习/结果/回首屏）
- 首屏运行写入技能库与 Critique
- 提案解析出可执行改进动作并显示在 App（3 条）
- 改进动作可在 App 标记完成（done/open）
- 三个改进动作全部 done（open=0）
- 已完成改进动作写入长期记忆（199→202）
- 改进动作以 improvement_hint 参与任务执行上下文
- 改进动作载入 RouteKernel 长期上下文（首屏/任务均可）
- mission active 推荐 agent_loop 实际应用并执行完成
- active preferred 路由优先于高级意图（待 worker 重启复验）
- direct 首屏回答不再写入技能库（SA EML/Critique 仍记录）
- active 路由不一致累计 2 次自动回滚 shadow（实机验证）
- App 任务中间步骤实时截图（running steps=8 / done steps=12）
- App 后端与模型区显示本地模型健康状态
- App 载入当前 DSH 本对话并实时显示（与 DSH GUI 同一 session）
- App DSH 接管区新增“载入当前 DSH 对话（实时）”按钮
- /api/agent/missions 检测 queued 自动拉起 mission worker（实机验证）
- 实机自主 mission 全链路：queued→worker→done steps=7（mission-366fae2f）
- 技能库清洗 improvement_hint/route 等控制步骤（35→26）
- 验收脚本结束自动回到 App 首屏（return_first_screen）
- App 无验收动作 30 秒后自动切到 DSH 本对话实时视图
- 自主任务面板显示任务执行器运行状态
- 技能按唯一步骤合并并丢弃空步骤技能（35→10）
- App 顶部 Super Agent 实时状态条（mode/active/技能/执行器）
- 首屏新增“DSH 会话”按钮，切换/载入过程全部可见
- App 可见操作流程截图（首屏→抽屉→Super Agent面板→配置→DSH实时）
- active 指标增加最近 10 次窗口（状态条显示）
- /api/agent/self_check 与状态条待办/提案/动作指标
- 实机接管 App：打开侧边栏“进入新版本”，点击后载入新缓存页面
- active 远程连续任务成功：active 12/19，近期 5/10
- self_check.skills 改为真实技能库数量，新增 eml_n
- 固定浏览器服务改为 CREATE_NO_WINDOW 无头启动；后台子进程统一无窗口
